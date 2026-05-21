# agents/planner.py
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from loguru import logger
from config import settings
from graph.state import TravelState
from tools.currency import get_exchange_rate
from tools.scorer import allocate_budget

llm = ChatOpenAI(
    model=settings.model_name,
    api_key=settings.openai_api_key,
    temperature=settings.temperature,
    max_tokens=settings.max_tokens
)

SYSTEM_PROMPT = """You are an expert travel planner.
Extract travel details from the user's request and respond in JSON only.

CITY SELECTION RULES:
- Single city mentioned → use that city
- Country mentioned → pick TOP 3-4 famous cities matching their interests and trip duration
- Continent mentioned → pick TOP 3-4 cities across different countries matching interests
- Always set destination to the FIRST city of the trip

EXAMPLES:
- "Thailand" + history/temples → ["Bangkok", "Chiang Mai", "Ayutthaya"]
- "Thailand" + beaches → ["Bangkok", "Phuket", "Koh Samui"]  
- "Thailand" + mix → ["Bangkok", "Chiang Mai", "Phuket", "Krabi"]
IMPORTANT: Always suggest MINIMUM 3 cities, ideally 4 cities for trips of 6+ days.
Distribute days evenly across cities based on trip duration.
For 8 days Thailand → Bangkok (3 days) + Chiang Mai (2 days) + Phuket (3 days)
For 10 days Europe → Paris (3 days) + Rome (3 days) + Barcelona (2 days) + Prague (2 days)
- "Europe" + history → ["Rome", "Athens", "Prague", "Vienna"]
- "Japan" → ["Tokyo", "Kyoto", "Osaka", "Nara"]
- "India" + culture → ["Delhi", "Jaipur", "Agra", "Varanasi"]

Respond ONLY in this JSON format:
{
    "destination": "first city, country",
    "origin": "city, country",
    "destination_country": "country name",
    "currency_code": "3 letter code e.g. THB",
    "departure_date": "YYYY-MM-DD",
    "return_date": "YYYY-MM-DD",
    "budget": EXACT total budget as number — this is for ALL travellers for the ENTIRE trip including flights hotels food transport experiences everything,
    "travellers": number,
    "travel_style": "budget or comfort or luxury",
    "interests": ["interest1", "interest2"],
    "cities": ["city1", "city2", "city3"],
    "sub_tasks": [
        "search flights from origin to first city on departure date",
        "find hotels in city1 under budget",
        "find hotels in city2 under budget",
        "get weather for city1 in travel month",
        "find top attractions in city1 matching interests",
        "find top attractions in city2 matching interests",
        "check visa requirements for Indian passport holders",
        "find transport between city1 and city2"
    ]
}
No extra text. JSON only."""

def planner_node(state: TravelState) -> TravelState:
    """
    Planner agent — extracts travel details from user query
    and creates a structured plan.
    """
    logger.info(f"Planner agent starting — query: {state['query']}")

    try:
        # call LLM to extract travel details
        response = llm.invoke([
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=state["query"])
        ])

        # parse JSON response
        import json
        content = response.content.strip()
        # remove markdown code blocks if present
        if "```" in content:
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
        plan = json.loads(content.strip())

        # get exchange rate for destination currency
        currency_code = plan.get("currency_code", "EUR")
        exchange_rate_info = get_exchange_rate("INR", currency_code)
        exchange_rate = exchange_rate_info["inverse"]

        # allocate budget across categories
        nights = (len(plan.get("sub_tasks", [])))
        try:
            from datetime import datetime
            dep = datetime.strptime(plan["departure_date"], "%Y-%m-%d")
            ret = datetime.strptime(plan["return_date"], "%Y-%m-%d")
            nights = max((ret - dep).days, 1)
        except:
            nights = 3

        budget_breakdown = allocate_budget(
            plan.get("budget", state.get("budget", 50000)),
            plan.get("travellers", 2),
            nights
        )

        logger.info(f"Plan created: {plan['destination']} — {nights} nights — ₹{plan.get('budget')}")

        return {
            **state,
            "destination": plan.get("destination", ""),
            "origin": plan.get("origin", "Mumbai, India"),
            "destination_country": plan.get("destination_country", ""),
            "currency_code": currency_code,
            "departure_date": plan.get("departure_date", ""),
            "return_date": plan.get("return_date", ""),
            "budget": plan.get("budget", state.get("budget", 50000)),
            "travellers": plan.get("travellers", 2),
            "travel_style": plan.get("travel_style", "comfort"),
            "interests": plan.get("interests", []),
            "sub_tasks": plan.get("sub_tasks", []),
            "cities": plan.get("cities", [plan.get("destination", "")]),
            "exchange_rate": exchange_rate,
            "budget_breakdown": budget_breakdown,
            "messages": state.get("messages", []) + [
                {"role": "assistant", "content": f"Plan created for {plan.get('destination')}"}
            ],
            "iteration": 0,
            "errors": []
        }

    except Exception as e:
        logger.error(f"Planner failed: {e}")
        return {
            **state,
            "errors": state.get("errors", []) + [str(e)]
        }


if __name__ == "__main__":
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

    result = planner_node(initial_state)

    print(f"\n✅ Plan created:")
    print(f"   Destination: {result['destination']}")
    print(f"   Dates: {result['departure_date']} → {result['return_date']}")
    print(f"   Budget: ₹{result['budget']:,}")
    print(f"   Travellers: {result['travellers']}")
    print(f"   Style: {result['travel_style']}")
    print(f"   Interests: {result['interests']}")
    print(f"   Exchange rate: 1 {result['currency_code']} = ₹{result['exchange_rate']}")
    print(f"\n   Budget breakdown:")
    for k, v in result['budget_breakdown'].items():
        print(f"     {k}: ₹{v:,}")
    print(f"\n   Sub-tasks:")
    for t in result['sub_tasks']:
        print(f"     — {t}")