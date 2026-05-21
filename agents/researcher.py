# agents/researcher.py
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from loguru import logger
from config import settings
from graph.state import TravelState
from tools.flight_search import search_flights
from tools.weather import get_weather
from tools.web_search import search_hotels, search_experiences, search_visa_info
from tools.maps import search_places
from tools.currency import get_exchange_rate
import json

llm = ChatOpenAI(
    model=settings.model_name,
    api_key=settings.openai_api_key,
    temperature=0.1
)


def _get_airport_codes(origin: str, destination: str) -> dict:
    """Use LLM to get IATA airport codes for cities."""
    response = llm.invoke([
        SystemMessage(content='Return only JSON with origin and destination IATA codes. Example: {"origin": "BOM", "destination": "CDG"}'),
        HumanMessage(content=f"IATA codes for {origin} and {destination}?")
    ])
    content = response.content.strip()
    if "```" in content:
        content = content.split("```")[1]
        if content.startswith("json"):
            content = content[4:]
    return json.loads(content.strip())


def researcher_node(state: TravelState) -> TravelState:
    """
    Researcher agent — calls all tools to gather
    flights, hotels, weather, experiences, visa info.
    Reads from state. Writes results back to state.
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
        from datetime import datetime
        nights = max((datetime.strptime(ret_date, "%Y-%m-%d") -
                      datetime.strptime(dep_date, "%Y-%m-%d")).days, 1)
    except:
        nights = 3

    # 1 — flights
    logger.info("Searching flights...")
    try:
        codes   = _get_airport_codes(origin, destination)
        flights = search_flights(codes["origin"], codes["destination"], dep_date, travellers)
    except Exception as e:
        logger.error(f"Flights: {e}")
        flights = []
        errors.append(f"Flights: {e}")

    # 2 — hotels
    logger.info("Searching hotels...")
    try:
        hotels = search_hotels(destination, budget_bd.get("hotel_per_night", 5000), style)
    except Exception as e:
        logger.error(f"Hotels: {e}")
        hotels = []
        errors.append(f"Hotels: {e}")

    # 3 — weather
    logger.info("Getting weather...")
    try:
        city    = destination.split(",")[0].strip()
        weather = get_weather(city, nights, dep_date)
    except Exception as e:
        logger.error(f"Weather: {e}")
        weather = []
        errors.append(f"Weather: {e}")

    # 4 — attractions
    logger.info("Searching attractions...")
    try:
        attractions = search_experiences(destination, interests)
    except Exception as e:
        logger.error(f"Attractions: {e}")
        attractions = []
        errors.append(f"Attractions: {e}")

    # 5 — visa info
    logger.info("Getting visa info...")
    try:
        visa_results = search_visa_info(state["destination_country"])
        if visa_results:
            # ask LLM to summarise cleanly
            raw_text = " ".join([r["content"] for r in visa_results[:3]])
            summary_response = llm.invoke([
                SystemMessage(content="You are a travel advisor. Summarise visa requirements in 3 clean bullet points. No forum text, no usernames, no 'Reply' buttons. Just facts."),
                HumanMessage(content=f"Summarise visa requirements for Indian passport holders visiting {state['destination_country']}:\n\n{raw_text[:1000]}")
            ])
            visa_info = {
                "required": True,
                "details": summary_response.content,
                "source": visa_results[0]["url"]
            }
        else:
            visa_info = {"required": True, "details": "Check your nearest embassy website for visa requirements."}
    except Exception as e:
        logger.error(f"Visa: {e}")
        visa_info = {"required": True, "details": "Check embassy website"}
        errors.append(f"Visa: {e}")

    logger.info(f"Research done — {len(flights)} flights, {len(hotels)} hotels, {len(weather)} weather days")

    return {
        **state,
        "flights":     flights,
        "hotels":      hotels,
        "weather":     weather,
        "attractions": attractions,
        "visa_info":   visa_info,
        "errors":      errors,
        "messages":    state.get("messages", []) + [
            {"role": "assistant", "content": f"Research complete — {len(flights)} flights, {len(hotels)} hotels found"}
        ]
    }


if __name__ == "__main__":
    from agents.planner import planner_node

    query = input("Enter your travel request: ").strip()

    initial_state = {
        "query": query,
        "destination": "", "origin": "", "destination_country": "",
        "currency_code": "", "departure_date": "", "return_date": "",
        "budget": 0, "travellers": 2, "travel_style": "comfort",
        "interests": [], "sub_tasks": [],
        "flights": [], "hotels": [], "attractions": [],
        "weather": [], "exchange_rate": 1.0, "visa_info": {},
        "transport_options": [], "top_flights": [], "top_hotels": [],
        "top_experiences": [], "budget_breakdown": {}, "score_chart_path": "",
        "itinerary": "", "report_draft": "",
        "hitl_status": "pending", "human_feedback": None,
        "final_report": None, "booking_references": [],
        "messages": [], "iteration": 0, "errors": []
    }

    print("\n🔄 Running Planner agent...")
    planned_state = planner_node(initial_state)
    print(f"✅ Destination: {planned_state['destination']}")
    print(f"✅ Dates: {planned_state['departure_date']} → {planned_state['return_date']}")

    print("\n🔄 Running Researcher agent...")
    result = researcher_node(planned_state)

    print(f"\n✅ Research complete:")
    print(f"   Flights:     {len(result['flights'])}")
    print(f"   Hotels:      {len(result['hotels'])}")
    print(f"   Weather:     {len(result['weather'])} days")
    print(f"   Attractions: {len(result['attractions'])}")
    print(f"   Visa:        {result['visa_info']['details'][:80]}...")
    if result['errors']:
        print(f"   Errors:      {result['errors']}")