# agents/planner.py
import json
import re
from datetime import datetime, timedelta

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from loguru import logger

from config import settings
from graph.state import TravelState, make_initial_state
from tools.currency import get_exchange_rate
from tools.scorer import allocate_budget
from tools.geo_lookup import lookup_city
from rag.retriever import get_personalisation_note

# timeout + a single retry so a slow/unreachable OpenAI endpoint fails fast
# into the offline fallback instead of hanging the request for a long time
llm = ChatOpenAI(
    model=settings.model_name,
    api_key=settings.openai_api_key or "sk-demo-mode-no-key-configured",
    temperature=settings.temperature,
    max_tokens=settings.max_tokens,
    timeout=12,
    max_retries=0,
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


def _fallback_plan(query: str, state: TravelState) -> dict:
    """
    Deterministic, offline plan builder used whenever the LLM is unavailable
    (no API key, network failure, or a malformed response). It understands
    the structured query the Streamlit UI always sends —
    "Go to X from Y, depart YYYY-MM-DD return YYYY-MM-DD, TOTAL BUDGET IS
    EXACTLY ₹N FOR ALL P PEOPLE ..." — and falls back to sensible defaults
    for anything it can't parse, so the pipeline always has a usable plan.
    """
    def _find(pattern, default=""):
        m = re.search(pattern, query, re.IGNORECASE)
        return m.group(1).strip() if m else default

    destination = _find(r"go to\s+(.+?)\s+from\b") or _find(r"trip to\s+(.+?)[,.]") or "Goa, India"
    origin = _find(r"\bfrom\s+(.+?),\s*depart") or "Mumbai, India"
    dep_date = _find(r"depart\s+(\d{4}-\d{2}-\d{2})")
    ret_date = _find(r"return\s+(\d{4}-\d{2}-\d{2})")
    budget_str = _find(r"BUDGET IS EXACTLY\s*₹?\s*([\d,]+)")
    pax_str = _find(r"FOR ALL\s+(\d+)\s+PEOPLE")
    style = _find(r"\bstyle\s+(budget|comfort|luxury)", "comfort").lower()
    interests_str = _find(r"interests:\s*(.+)$")

    if not dep_date:
        dep_date = (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d")
    if not ret_date:
        try:
            ret_date = (datetime.strptime(dep_date, "%Y-%m-%d") + timedelta(days=4)).strftime("%Y-%m-%d")
        except ValueError:
            ret_date = (datetime.now() + timedelta(days=34)).strftime("%Y-%m-%d")

    try:
        budget = float(budget_str.replace(",", "")) if budget_str else float(state.get("budget") or 80000)
    except ValueError:
        budget = float(state.get("budget") or 80000)

    travellers = int(pax_str) if pax_str.isdigit() else int(state.get("travellers") or 2)
    interests = [i.strip() for i in interests_str.split(",") if i.strip()] or ["sightseeing", "local food"]
    travel_style = style if style in ("budget", "comfort", "luxury") else (state.get("travel_style") or "comfort")

    geo = lookup_city(destination)

    logger.warning("Planner running in offline fallback mode (LLM unavailable) — using rule-based extraction")

    return {
        "destination": destination,
        "origin": origin,
        "destination_country": geo["country"],
        "currency_code": geo["currency_code"],
        "departure_date": dep_date,
        "return_date": ret_date,
        "budget": budget,
        "travellers": travellers,
        "travel_style": travel_style,
        "interests": interests,
        "cities": [destination],
        "sub_tasks": [
            f"search flights from {origin} to {destination} on {dep_date}",
            f"find hotels in {destination} under budget",
            f"get weather for {destination} in travel month",
            f"find top attractions in {destination} matching interests",
            "check visa requirements for Indian passport holders",
        ],
    }


def planner_node(state: TravelState) -> TravelState:
    """
    Planner agent — extracts travel details from the user query and creates
    a structured plan. Uses the LLM when an API key is configured; otherwise
    (or if the LLM call fails for any reason) falls back to deterministic
    rule-based extraction so the pipeline never stalls or crashes.
    """
    logger.info(f"Planner agent starting — query: {state['query']}")
    errors = list(state.get("errors", []))
    plan = None

    if not settings.demo_mode:
        try:
            response = llm.invoke([
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=state["query"])
            ])
            content = response.content.strip()
            if "```" in content:
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
            plan = json.loads(content.strip())
        except Exception as e:
            logger.error(f"Planner LLM call failed — falling back to offline plan: {e}")
            errors.append(f"Planner (LLM unavailable, used offline fallback): {e}")

    if plan is None:
        plan = _fallback_plan(state["query"], state)

    try:
        currency_code = (plan.get("currency_code") or "USD").upper()
        exchange_rate_info = get_exchange_rate("INR", currency_code)
        exchange_rate = exchange_rate_info["inverse"]

        try:
            dep = datetime.strptime(plan["departure_date"], "%Y-%m-%d")
            ret = datetime.strptime(plan["return_date"], "%Y-%m-%d")
            nights = max((ret - dep).days, 1)
        except Exception:
            nights = 3

        budget_breakdown = allocate_budget(
            plan.get("budget", state.get("budget", 50000)),
            plan.get("travellers", 2),
            nights
        )

        destination = plan.get("destination", "")
        logger.info(f"Plan created: {destination} — {nights} nights — ₹{plan.get('budget')}")

        return {
            **state,
            "destination": destination,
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
            "cities": plan.get("cities", [destination]),
            "exchange_rate": exchange_rate,
            "budget_breakdown": budget_breakdown,
            "past_trip_note": get_personalisation_note(destination),
            "messages": state.get("messages", []) + [
                {"role": "assistant", "content": f"Plan created for {destination}"}
            ],
            "iteration": 0,
            "errors": errors,
        }

    except Exception as e:
        logger.error(f"Planner failed: {e}")
        return {
            **state,
            "errors": errors + [str(e)],
        }


if __name__ == "__main__":
    query = input("Enter your travel request: ").strip()
    result = planner_node(make_initial_state(query))

    print("\n✅ Plan created:")
    print(f"   Destination: {result['destination']}")
    print(f"   Dates: {result['departure_date']} → {result['return_date']}")
    print(f"   Budget: ₹{result['budget']:,}")
    print(f"   Travellers: {result['travellers']}")
    print(f"   Style: {result['travel_style']}")
    print(f"   Interests: {result['interests']}")
    print(f"   Exchange rate: 1 {result['currency_code']} = ₹{result['exchange_rate']}")
    print("\n   Budget breakdown:")
    for k, v in result['budget_breakdown'].items():
        print(f"     {k}: ₹{v:,}")
    print("\n   Sub-tasks:")
    for t in result['sub_tasks']:
        print(f"     — {t}")
