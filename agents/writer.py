# agents/writer.py
from datetime import datetime, timedelta

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from loguru import logger

from config import settings
from graph.state import TravelState, make_initial_state

# timeout + a single retry so a slow/unreachable OpenAI endpoint fails fast
# into the offline fallback instead of hanging the request for a long time
llm = ChatOpenAI(
    model=settings.model_name,
    api_key=settings.openai_api_key or "sk-demo-mode-no-key-configured",
    temperature=0.7,
    max_tokens=4096,
    timeout=12,
    max_retries=0,
)

SYSTEM_PROMPT = """You are an expert travel writer creating detailed day-by-day itineraries.
Write in a friendly, engaging tone. Be specific with timings, costs, and practical tips.
Always include:
- Morning, afternoon, evening activities each day
- Specific restaurant recommendations for each meal
- Transport between locations with estimated time and cost
- Weather appropriate clothing tips
- Money saving tips for budget travellers
- Local phrases in the destination language
Format as clean markdown with emojis."""


def _trip_nights(state: TravelState) -> int:
    try:
        dep = datetime.strptime(state["departure_date"], "%Y-%m-%d")
        ret = datetime.strptime(state["return_date"], "%Y-%m-%d")
        return max((ret - dep).days, 1)
    except Exception:
        return 3


def _fallback_itinerary(state: TravelState) -> str:
    """
    Deterministic, template-based itinerary used when the LLM is unavailable.
    Assembles a real day-by-day plan from the data already gathered by the
    researcher/optimiser (flights, hotel, weather, experiences, budget) so
    the trip is still fully usable end-to-end without an OpenAI key.
    """
    nights = _trip_nights(state)
    flight = state["top_flights"][0] if state["top_flights"] else {}
    hotel = state["top_hotels"][0] if state["top_hotels"] else {}
    experiences = state["top_experiences"] or []
    weather = state["weather"] or []
    budget = state["budget_breakdown"] or {}
    dest = state["destination"] or "your destination"

    try:
        dep = datetime.strptime(state["departure_date"], "%Y-%m-%d")
    except Exception:
        dep = datetime.now()

    lines = [
        f"# 🧳 {nights}-Day Trip to {dest}",
        "",
        f"**Dates:** {state.get('departure_date', 'TBD')} → {state.get('return_date', 'TBD')}  ",
        f"**Travellers:** {state.get('travellers', 2)}  ",
        f"**Style:** {state.get('travel_style', 'comfort').title()}  ",
        f"**Estimated total budget:** ₹{budget.get('total', 0):,}",
        "",
        "> ℹ️ Generated in offline demo mode (no OpenAI key configured) — this itinerary is "
        "assembled directly from live flight, hotel, weather and experience data rather than "
        "an LLM narrative. Add an `OPENAI_API_KEY` to `.env` for a fully written, personalised itinerary.",
        "",
    ]

    if state.get("past_trip_note"):
        lines += [f"📌 *{state['past_trip_note']}*", ""]

    lines += ["## ✈️ Getting there", ""]
    if flight:
        lines.append(
            f"- **{flight.get('airline', 'TBD')} {flight.get('flight_number', '')}** — "
            f"departs {flight.get('departure_time', 'TBD')}, arrives {flight.get('arrival_time', 'TBD')} "
            f"({flight.get('duration', 'TBD')}) — ₹{flight.get('price_per_person', 0):,} per person"
        )
    else:
        lines.append("- Flight options will be shown once researched.")

    lines += ["", "## 🏨 Where you're staying", ""]
    if hotel:
        lines.append(
            f"- **{hotel.get('name', 'Hotel')}** ({hotel.get('stars', '')}) — "
            f"{hotel.get('area', dest)} — ₹{hotel.get('price_per_night', budget.get('hotel_per_night', 5000)):,}/night  \n"
            f"  {hotel.get('highlights', '')}"
        )
    else:
        lines.append("- Hotel options will be shown once researched.")

    lines += ["", "## 📅 Day-by-day plan", ""]
    per_day = max(1, -(-len(experiences) // nights)) if experiences else 0  # ceil division
    for day in range(1, nights + 1):
        day_date = (dep + timedelta(days=day - 1)).strftime("%Y-%m-%d")
        w = weather[day - 1] if day - 1 < len(weather) else (weather[-1] if weather else {})
        lines.append(f"### Day {day} — {day_date}")
        if w:
            lines.append(f"🌤️ {w.get('description', 'Pleasant weather expected')} · {w.get('temp_min', '')}–{w.get('temp_max', '')}°C")
        day_exps = experiences[(day - 1) * per_day: day * per_day] if per_day else []
        if day_exps:
            for e in day_exps:
                lines.append(f"- **{e.get('name', 'Activity')}** ({e.get('duration', '2-3 hours')}) — ₹{e.get('estimated_cost', 0):,} — {e.get('description', '')}")
        else:
            lines.append("- Free time to explore at your own pace, local café hopping, or an optional day trip.")
        lines.append("- 🍽️ Try a well-rated local restaurant for lunch and dinner — check the visa & tips page for suggestions.")
        lines.append("")

    lines += ["## 💰 Budget breakdown", ""]
    for label, key in [("Flights", "flights"), ("Hotel", "hotel"), ("Experiences", "experiences"),
                        ("Food", "food"), ("Transport", "transport"), ("Miscellaneous", "miscellaneous")]:
        if key in budget:
            lines.append(f"- {label}: ₹{budget[key]:,}")

    lines += [
        "",
        "## 📝 Practical tips",
        "- Apply for your visa at least 4 weeks before departure.",
        "- Notify your bank of international travel to avoid card blocks.",
        "- Get a local eSIM or roaming plan before you land.",
        "- Download offline maps for your destination.",
        "- Carry a printed and digital copy of every booking reference.",
        "- Purchase travel insurance before you fly.",
        "",
        f"**Have a wonderful trip to {dest}! 🌍✈️**",
    ]

    return "\n".join(lines)


def writer_node(state: TravelState) -> TravelState:
    """
    Writer agent — generates the complete day-by-day itinerary using all
    researched and optimised data. Uses the LLM when available; otherwise
    (or if the call fails) falls back to a deterministic template so the
    user always gets a complete, usable itinerary.
    """
    logger.info("Writer agent starting...")
    errors = list(state.get("errors", []))

    if settings.demo_mode:
        itinerary = _fallback_itinerary(state)
        return {
            **state,
            "itinerary": itinerary,
            "report_draft": itinerary,
            "hitl_status": "pending",
            "errors": errors,
            "messages": state.get("messages", []) + [
                {"role": "assistant", "content": "Itinerary written (offline demo mode) — awaiting your approval"}
            ]
        }

    # build context for LLM
    flight = state["top_flights"][0] if state["top_flights"] else {}
    hotel = state["top_hotels"][0] if state["top_hotels"] else {}
    weather_summary = ", ".join([
        f"{w['date']}: {w['description']} {w['temp_min']}-{w['temp_max']}°C"
        for w in state["weather"][:3]
    ])
    experiences = "\n".join([
        f"- {e['name']}: {e.get('description', '')} ({e.get('duration', '')})"
        for e in state["top_experiences"]
    ])
    budget = state["budget_breakdown"]

    prompt = f"""
Create a complete day-by-day travel itinerary with this information:

TRIP DETAILS:
- Destination: {state['destination']}
- Origin: {state['origin']}
- Dates: {state['departure_date']} to {state['return_date']}
- Travellers: {state['travellers']} people
- Travel style: {state['travel_style']}
- Interests: {', '.join(state['interests'])}
- Exchange rate: 1 {state['currency_code']} = ₹{state['exchange_rate']}
{f"- Note: {state['past_trip_note']}" if state.get('past_trip_note') else ""}

SELECTED FLIGHT:
- {flight.get('airline', 'TBD')} {flight.get('flight_number', '')}
- Departure: {flight.get('departure_time', 'TBD')} | Arrival: {flight.get('arrival_time', 'TBD')}
- Duration: {flight.get('duration', 'TBD')} | Price: ₹{flight.get('price_per_person', 0):,} per person

SELECTED HOTEL:
- {hotel.get('title', hotel.get('name', 'TBD'))}
- Price: ₹{hotel.get('price_per_night', budget.get('hotel_per_night', 5000)):,}/night

WEATHER:
{weather_summary}

TOP EXPERIENCES:
{experiences}

BUDGET BREAKDOWN:
- Total: ₹{budget.get('total', 0):,}
- Flights: ₹{budget.get('flights', 0):,}
- Hotel: ₹{budget.get('hotel', 0):,}
- Experiences: ₹{budget.get('experiences', 0):,}
- Food: ₹{budget.get('food', 0):,}
- Transport: ₹{budget.get('transport', 0):,}

VISA INFO:
{state['visa_info'].get('details', 'Check embassy website')[:200]}

Write a complete itinerary covering every day of the trip.
Include a summary section at the top with total cost and key highlights.
End with practical tips section covering visa, currency, SIM card, packing.
"""

    try:
        response = llm.invoke([
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=prompt)
        ])

        itinerary = response.content
        logger.info(f"Itinerary written — {len(itinerary)} characters")

        return {
            **state,
            "itinerary": itinerary,
            "report_draft": itinerary,
            "hitl_status": "pending",
            "errors": errors,
            "messages": state.get("messages", []) + [
                {"role": "assistant", "content": "Itinerary written — awaiting your approval"}
            ]
        }

    except Exception as e:
        logger.error(f"Writer LLM call failed — using offline fallback itinerary: {e}")
        itinerary = _fallback_itinerary(state)
        return {
            **state,
            "itinerary": itinerary,
            "report_draft": itinerary,
            "hitl_status": "pending",
            "errors": errors + [f"Writer (LLM unavailable, used offline fallback): {e}"],
            "messages": state.get("messages", []) + [
                {"role": "assistant", "content": "Itinerary written (offline fallback) — awaiting your approval"}
            ]
        }


if __name__ == "__main__":
    from agents.planner import planner_node
    from agents.researcher import researcher_node
    from agents.optimiser import optimiser_node

    query = input("Enter your travel request: ").strip()
    state = make_initial_state(query)

    print("\n🔄 Planner..."); state = planner_node(state)
    print(f"✅ {state['destination']}")

    print("\n🔄 Researcher..."); state = researcher_node(state)
    print(f"✅ {len(state['flights'])} flights, {len(state['hotels'])} hotels")

    print("\n🔄 Optimiser..."); state = optimiser_node(state)
    print("✅ Top flights scored")

    print("\n🔄 Writer...")
    state = writer_node(state)

    print(f"\n✅ Itinerary generated ({len(state['itinerary'])} characters)")
    print("\n" + "="*50)
    print(state["itinerary"][:2000])
    print("\n... (truncated)")
