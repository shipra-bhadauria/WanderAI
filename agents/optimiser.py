# agents/optimiser.py
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from loguru import logger
from config import settings
from graph.state import TravelState
from tools.scorer import score_flights, generate_price_chart
import json

llm = ChatOpenAI(
    model=settings.model_name,
    api_key=settings.openai_api_key,
    temperature=0.1
)


def optimiser_node(state: TravelState) -> TravelState:
    """
    Optimiser agent — scores all options using pandas weighted model.
    Extracts real hotel names using LLM.
    Picks top experiences matching user interests.
    Generates price comparison chart.
    This is the data science layer — PG Diploma in action.
    """
    logger.info("Optimiser agent starting...")
    errors = list(state.get("errors", []))

    # 1 — score flights
    logger.info("Scoring flights...")
    try:
        top_flights = score_flights(
            state["flights"],
            state["budget_breakdown"].get("flights", 50000),
            state["travel_style"]
        )
    except Exception as e:
        logger.error(f"Flight scoring: {e}")
        top_flights = state["flights"][:3]
        errors.append(f"Flight scoring: {e}")

    # 2 — extract real hotel names using LLM
    logger.info("Extracting real hotel names...")
    try:
        raw_hotel_text = " ".join([
            h.get("content", "") + " " + h.get("title", "")
            for h in state["hotels"][:5]
        ])

        hotel_response = llm.invoke([
            SystemMessage(content="""You are a hotel data extractor.
Extract ONLY real specific hotel brand names from the text.

VALID hotel names examples:
Park Hyatt, Marriott, Hilton, Ibis, Novotel, Holiday Inn,
Sheraton, Westin, Four Seasons, Radisson, Le Meridien,
Taj, Oberoi, ITC, Mandarin Oriental, W Hotel,
local boutique hotels with specific proper names.

INVALID — never return these:
- "Best Comfort Hotel"
- "10 Best Hotels in X"
- "Budget Hotels in X"
- "Top Hotels"
- Any article title or website name
- Generic descriptions

Return JSON array only. No extra text:
[
  {
    "name": "specific hotel name e.g. Park Hyatt Tokyo",
    "area": "neighbourhood or area",
    "stars": "3-star or 4-star or 5-star",
    "price_per_night": estimated price in INR as integer,
    "highlights": "one specific fact about this hotel"
  }
]

If you cannot find 6 real hotel names from the text,
use well-known chains with the city name:
e.g. "Ibis Bangkok Riverside", "Novotel Tokyo Shinjuku", "Marriott Paris Champs Elysees"
"""),
            HumanMessage(content=f"""
                Destination: {state['destination']}
                Budget per night: ₹{state['budget_breakdown'].get('hotel_per_night', 5000)}
                Travel style: {state['travel_style']}

                Extract 6 real hotels. Give DIFFERENT prices for each:
                - 3-star option: around ₹{int(state['budget_breakdown'].get('hotel_per_night', 5000) * 0.8):,}/night
                - 4-star option: around ₹{int(state['budget_breakdown'].get('hotel_per_night', 5000) * 1.2):,}/night
                - 5-star option: around ₹{int(state['budget_breakdown'].get('hotel_per_night', 5000) * 1.8):,}/night

                Content:
                {raw_hotel_text[:2000]}
                """)
        ])

        content = hotel_response.content.strip()
        if "```" in content:
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
        top_hotels = json.loads(content.strip())

    except Exception as e:
        logger.error(f"Hotel extraction: {e}")
        city = state['destination'].split(',')[0].strip()
        base_price = state['budget_breakdown'].get('hotel_per_night', 5000)
        top_hotels = [
            {
                "name": f"Ibis {city}",
                "area": "City centre",
                "stars": "3-star",
                "price_per_night": base_price,
                "highlights": "Budget friendly, well connected to transport"
            },
            {
                "name": f"Novotel {city}",
                "area": "Downtown",
                "stars": "4-star",
                "price_per_night": int(base_price * 1.3),
                "highlights": "Modern amenities, excellent service"
            },
            {
                "name": f"Marriott {city}",
                "area": "Business district",
                "stars": "5-star",
                "price_per_night": int(base_price * 1.8),
                "highlights": "Premium experience, rooftop pool"
            },
        ]
        errors.append(f"Hotels: {e}")

    # 3 — pick top experiences using LLM
    logger.info("Selecting top experiences...")
    try:
        attractions_text = "\n".join([
            f"- {a['title']}: {a['content'][:100]}"
            for a in state["attractions"][:8]
        ])

        exp_response = llm.invoke([
            SystemMessage(content="""Pick top 6 experiences matching user interests.
                Return JSON array only:
                [
                {
                    "name": "experience name",
                    "description": "one line description",
                    "duration": "e.g. 2-3 hours",
                    "estimated_cost": cost in INR as integer,
                    "category": "museum or tour or activity or food or adventure"
                }
                ]"""),
           HumanMessage(content=f"""
                Interests: {state['interests']}
                Destination: {state['destination']}
                Budget for experiences: ₹{state['budget_breakdown'].get('experiences', 5000)}

                Rules:
                - Pick specific activities not article titles
                - Duration must be realistic e.g. "2-3 hours" not "7 days"
                - Must match interests: {state['interests']}

                Available attractions:
                {attractions_text}
                """)
        ])

        content = exp_response.content.strip()
        if "```" in content:
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
        top_experiences = json.loads(content.strip())

    except Exception as e:
        logger.error(f"Experience selection: {e}")
        top_experiences = [
            {
                "name": a["title"],
                "description": a["content"][:100],
                "duration": "2-3 hours",
                "estimated_cost": 2000,
                "category": "attraction"
            }
            for a in state["attractions"][:3]
        ]
        errors.append(f"Experiences: {e}")

    # 4 — generate price chart
    logger.info("Generating price chart...")
    try:
        chart_path = generate_price_chart(top_flights)
    except Exception as e:
        logger.error(f"Chart: {e}")
        chart_path = ""
        errors.append(f"Chart: {e}")

    logger.info(f"Optimiser done — {len(top_flights)} flights, {len(top_hotels)} hotels, {len(top_experiences)} experiences")

    return {
        **state,
        "top_flights":      top_flights,
        "top_hotels":       top_hotels,
        "top_experiences":  top_experiences,
        "score_chart_path": chart_path,
        "errors":           errors,
        "messages":         state.get("messages", []) + [
            {"role": "assistant", "content": f"Optimiser selected top {len(top_flights)} flights, {len(top_hotels)} hotels, {len(top_experiences)} experiences"}
        ]
    }


if __name__ == "__main__":
    from agents.planner import planner_node
    from agents.researcher import researcher_node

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

    print("\n🔄 Planner...")
    state = planner_node(initial_state)
    print(f"✅ {state['destination']}")

    print("\n🔄 Researcher...")
    state = researcher_node(state)
    print(f"✅ {len(state['flights'])} flights, {len(state['hotels'])} hotels")

    print("\n🔄 Optimiser...")
    state = optimiser_node(state)

    print(f"\n✅ Top flights:")
    for f in state["top_flights"]:
        print(f"   {f.get('label','')}: {f['airline']} ₹{f['price_per_person']:,}")

    print(f"\n✅ Top hotels:")
    for h in state["top_hotels"]:
        print(f"   {h.get('name','')} — {h.get('stars','')} — ₹{h.get('price_per_night',0):,}/night")

    print(f"\n✅ Top experiences:")
    for e in state["top_experiences"]:
        print(f"   {e['name']} — {e['duration']}")

    print(f"\n✅ Chart: {state['score_chart_path']}")