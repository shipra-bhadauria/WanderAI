# agents/researcher.py
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from loguru import logger

from config import settings
from graph.state import TravelState, make_initial_state
from tools.flight_search import search_flights
from tools.weather import get_weather
from tools.web_search import search_hotels, search_experiences, search_visa_info
from tools.maps import get_distance
from tools.geo_lookup import lookup_city

# timeout + a single retry so a slow/unreachable OpenAI endpoint fails fast
# into the offline fallback instead of hanging the request for a long time
llm = ChatOpenAI(
    model=settings.model_name,
    api_key=settings.openai_api_key or "sk-demo-mode-no-key-configured",
    temperature=0.1,
    timeout=12,
    max_retries=0,
)


def _get_airport_codes(origin: str, destination: str) -> dict:
    """
    Resolve IATA airport codes for two cities.
    Uses the LLM when a key is configured; otherwise (or on any failure)
    falls back to the offline city lookup table so flight search always
    has something to search with.
    """
    if not settings.demo_mode:
        try:
            response = llm.invoke([
                SystemMessage(content='Return only JSON with origin and destination IATA codes. Example: {"origin": "BOM", "destination": "CDG"}'),
                HumanMessage(content=f"IATA codes for {origin} and {destination}?")
            ])
            content = response.content.strip()
            if "```" in content:
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
            codes = json.loads(content.strip())
            if codes.get("origin") and codes.get("destination"):
                return codes
        except Exception as e:
            logger.warning(f"Airport code lookup via LLM failed, using offline table: {e}")

    return {
        "origin": lookup_city(origin)["iata"],
        "destination": lookup_city(destination)["iata"],
    }


def _research_flights(origin, destination, dep_date, travellers, budget_bd):
    """
    Searches flights anchored to the traveller's OWN budget allocation
    (budget_breakdown["flights"], set from the total trip budget they
    entered — see tools/scorer.allocate_budget) rather than a fixed
    per-route price table, so a ₹40k trip and a ₹80k trip actually come
    back with proportionally different flight prices.
    """
    codes = _get_airport_codes(origin, destination)
    target_total_flight_budget = budget_bd.get("flights", 50000)
    target_price_per_person = target_total_flight_budget / max(travellers, 1)
    return search_flights(
        codes["origin"], codes["destination"], dep_date, travellers,
        target_price_per_person=target_price_per_person
    )


def _research_hotels(destination, budget_bd, style):
    return search_hotels(destination, budget_bd.get("hotel_per_night", 5000), style)


def _research_weather(city, nights, dep_date):
    return get_weather(city, nights, dep_date)


def _research_attractions(destination, interests):
    return search_experiences(destination, interests)


def _research_visa(destination_country):
    """Look up + (optionally) LLM-summarise visa info. Returns the visa_info dict."""
    visa_results = search_visa_info(destination_country)
    if not visa_results:
        return {"required": True, "details": "Check your nearest embassy website for visa requirements."}

    if not settings.demo_mode:
        raw_text = " ".join([r["content"] for r in visa_results[:3]])
        summary_response = llm.invoke([
            SystemMessage(content="You are a travel advisor. Summarise visa requirements in 3 clean bullet points. No forum text, no usernames, no 'Reply' buttons. Just facts."),
            HumanMessage(content=f"Summarise visa requirements for Indian passport holders visiting {destination_country}:\n\n{raw_text[:1000]}")
        ])
        return {
            "required": True,
            "details": summary_response.content,
            "source": visa_results[0]["url"]
        }

    return {
        "required": True,
        "details": visa_results[0].get("content", "Check your nearest embassy website for visa requirements.")[:400],
        "source": visa_results[0].get("url", "")
    }


def _research_transport(destination):
    city = destination.split(",")[0].strip()
    transfer = get_distance(f"{city} Airport", f"{city} city centre")
    return [{
        **transfer,
        "type": "Airport transfer",
        "mode": "Taxi / metro",
    }]


def researcher_node(state: TravelState) -> TravelState:
    """
    Researcher agent — calls all tools to gather
    flights, hotels, weather, experiences, visa info.
    Reads from state. Writes results back to state.

    All six research sub-tasks are independent of each other (none reads
    another's output), so they run concurrently in a thread pool instead of
    one after another — this is the single biggest latency win in the
    pipeline, since each sub-task is a network call with its own multi-second
    timeout. Every sub-task is still individually wrapped so one failing API
    never stops the others — the pipeline always moves forward with whatever
    it found (real data where possible, realistic mock data otherwise).
    """
    logger.info(f"Researcher starting — {state['destination']}")

    destination  = state["destination"]
    origin       = state["origin"]
    dep_date     = state["departure_date"]
    ret_date     = state["return_date"]
    travellers   = state["travellers"]
    interests    = state["interests"]
    budget_bd    = state["budget_breakdown"]
    style        = state["travel_style"]
    errors       = list(state.get("errors", []))

    # calculate number of nights
    try:
        nights = max((datetime.strptime(ret_date, "%Y-%m-%d") -
                      datetime.strptime(dep_date, "%Y-%m-%d")).days, 1)
    except Exception:
        nights = 3

    city = destination.split(",")[0].strip()

    jobs = {
        "flights":     (_research_flights, (origin, destination, dep_date, travellers, budget_bd), []),
        "hotels":      (_research_hotels, (destination, budget_bd, style), []),
        "weather":     (_research_weather, (city, nights, dep_date), []),
        "attractions": (_research_attractions, (destination, interests), []),
        "visa_info":   (_research_visa, (state["destination_country"],),
                         {"required": True, "details": "Check embassy website"}),
        "transport":   (_research_transport, (destination,), []),
    }

    results = {}
    logger.info("Running research sub-tasks in parallel...")
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        futures = {
            name: pool.submit(fn, *args)
            for name, (fn, args, _default) in jobs.items()
        }
        for name, future in futures.items():
            _fn, _args, default = jobs[name]
            try:
                results[name] = future.result()
            except Exception as e:
                logger.error(f"{name.capitalize()}: {e}")
                results[name] = default
                errors.append(f"{name.capitalize()}: {e}")

    flights            = results["flights"]
    hotels             = results["hotels"]
    weather            = results["weather"]
    attractions        = results["attractions"]
    visa_info          = results["visa_info"]
    transport_options  = results["transport"]

    logger.info(f"Research done — {len(flights)} flights, {len(hotels)} hotels, {len(weather)} weather days")

    return {
        **state,
        "flights":           flights,
        "hotels":            hotels,
        "weather":           weather,
        "attractions":       attractions,
        "visa_info":         visa_info,
        "transport_options": transport_options,
        "errors":            errors,
        "messages":    state.get("messages", []) + [
            {"role": "assistant", "content": f"Research complete — {len(flights)} flights, {len(hotels)} hotels found"}
        ]
    }


if __name__ == "__main__":
    from agents.planner import planner_node

    query = input("Enter your travel request: ").strip()
    planned_state = planner_node(make_initial_state(query))
    print(f"✅ Destination: {planned_state['destination']}")
    print(f"✅ Dates: {planned_state['departure_date']} → {planned_state['return_date']}")

    print("\n🔄 Running Researcher agent...")
    result = researcher_node(planned_state)

    print("\n✅ Research complete:")
    print(f"   Flights:     {len(result['flights'])}")
    print(f"   Hotels:      {len(result['hotels'])}")
    print(f"   Weather:     {len(result['weather'])} days")
    print(f"   Attractions: {len(result['attractions'])}")
    print(f"   Visa:        {result['visa_info']['details'][:80]}...")
    if result['errors']:
        print(f"   Errors:      {result['errors']}")
