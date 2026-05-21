# agents/writer.py
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from loguru import logger
from config import settings
from graph.state import TravelState

llm = ChatOpenAI(
    model=settings.model_name,
    api_key=settings.openai_api_key,
    temperature=0.7,
    max_tokens=4096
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


def writer_node(state: TravelState) -> TravelState:
    """
    Writer agent — generates complete day-by-day itinerary
    using all researched and optimised data.
    """
    logger.info("Writer agent starting...")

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
            "messages": state.get("messages", []) + [
                {"role": "assistant", "content": "Itinerary written — awaiting your approval"}
            ]
        }

    except Exception as e:
        logger.error(f"Writer failed: {e}")
        return {
            **state,
            "errors": state.get("errors", []) + [f"Writer: {e}"]
        }


if __name__ == "__main__":
    from agents.planner import planner_node
    from agents.researcher import researcher_node
    from agents.optimiser import optimiser_node

    query = input("Enter your travel request: ").strip()

    initial_state = {
        "query": query,
        "destination": "", "origin": "", "destination_country": "",
        "currency_code": "", "departure_date": "", "return_date": "",
        "budget": 0, "travellers": 2, "travel_style": "comfort",
        "interests": [], "sub_tasks": [], "cities": [],
        "flights": [], "hotels": [], "attractions": [],
        "weather": [], "exchange_rate": 1.0, "visa_info": {},
        "transport_options": [], "top_flights": [], "top_hotels": [],
        "top_experiences": [], "budget_breakdown": {}, "score_chart_path": "",
        "itinerary": "", "report_draft": "",
        "hitl_status": "pending", "human_feedback": None,
        "final_report": None, "booking_references": [],
        "messages": [], "iteration": 0, "errors": []
    }

    print("\n🔄 Planner..."); state = planner_node(initial_state)
    print(f"✅ {state['destination']}")

    print("\n🔄 Researcher..."); state = researcher_node(state)
    print(f"✅ {len(state['flights'])} flights, {len(state['hotels'])} hotels")

    print("\n🔄 Optimiser..."); state = optimiser_node(state)
    print(f"✅ Top flights scored")

    print("\n🔄 Writer...")
    state = writer_node(state)

    print(f"\n✅ Itinerary generated ({len(state['itinerary'])} characters)")
    print("\n" + "="*50)
    print(state["itinerary"][:2000])
    print("\n... (truncated)")