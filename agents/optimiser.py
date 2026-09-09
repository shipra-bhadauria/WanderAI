# agents/optimiser.py
import json
from concurrent.futures import ThreadPoolExecutor

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from loguru import logger

from config import settings
from graph.state import TravelState, make_initial_state
from tools.scorer import score_flights, generate_price_chart

# timeout + a single retry so a slow/unreachable OpenAI endpoint fails fast
# into the offline fallback instead of hanging the request for a long time
llm = ChatOpenAI(
    model=settings.model_name,
    api_key=settings.openai_api_key or "sk-demo-mode-no-key-configured",
    temperature=0.1,
    timeout=12,
    max_retries=0,
)

# Generic, interest-agnostic experiences used only when neither live search
# results nor the LLM are available — keeps the itinerary from ever showing
# zero experiences.
_GENERIC_EXPERIENCES = [
    {"name": "Guided city walking tour", "description": "Orientation walk through the historic centre with a local guide", "duration": "2-3 hours", "estimated_cost": 1500, "category": "tour"},
    {"name": "Local food tasting trail", "description": "Sample signature dishes and street food at a few well-rated spots", "duration": "2 hours", "estimated_cost": 1800, "category": "food"},
    {"name": "Iconic landmark visit", "description": "Visit the destination's most famous sight with skip-the-line entry", "duration": "2-3 hours", "estimated_cost": 2200, "category": "attraction"},
    {"name": "Local market & shopping stroll", "description": "Explore a popular market for souvenirs and local crafts", "duration": "1-2 hours", "estimated_cost": 1000, "category": "activity"},
    {"name": "Sunset viewpoint experience", "description": "Catch the sunset from a well-known scenic viewpoint", "duration": "1 hour", "estimated_cost": 500, "category": "activity"},
    {"name": "Museum or cultural site visit", "description": "Explore a top-rated museum or cultural landmark", "duration": "2 hours", "estimated_cost": 1200, "category": "museum"},
]


def _fallback_hotels(state: TravelState) -> list[dict]:
    city = state['destination'].split(',')[0].strip() or "the city"
    base_price = state['budget_breakdown'].get('hotel_per_night', 5000)
    return [
        {"name": f"Ibis {city}", "area": "City centre", "stars": "3-star",
         "price_per_night": base_price, "highlights": "Budget friendly, well connected to transport"},
        {"name": f"Novotel {city}", "area": "Downtown", "stars": "4-star",
         "price_per_night": int(base_price * 1.3), "highlights": "Modern amenities, excellent service"},
        {"name": f"Marriott {city}", "area": "Business district", "stars": "5-star",
         "price_per_night": int(base_price * 1.8), "highlights": "Premium experience, rooftop pool"},
    ]


# Relative cost weights for the generic fallback list — preserves the
# original "some experiences cost more than others" variety, but the
# absolute ₹ amount is rescaled to the traveller's actual experiences
# budget in _scaled_generic_experiences() below, instead of ever using
# these numbers directly.
_GENERIC_EXPERIENCE_WEIGHTS = [1.5, 1.8, 2.2, 1.0, 0.5, 1.2]


def _experiences_budget(state: TravelState) -> float:
    return state.get('budget_breakdown', {}).get('experiences', 9000) or 9000


def _scaled_generic_experiences(state: TravelState) -> list[dict]:
    """_GENERIC_EXPERIENCES with each estimated_cost rescaled so the set
    totals the traveller's real experiences budget, keeping the same
    relative spread (a landmark visit costs more than a sunset viewpoint)."""
    total_budget = _experiences_budget(state)
    total_weight = sum(_GENERIC_EXPERIENCE_WEIGHTS)
    scaled = []
    for exp, weight in zip(_GENERIC_EXPERIENCES, _GENERIC_EXPERIENCE_WEIGHTS):
        scaled.append({
            **exp,
            "estimated_cost": max(round(total_budget * weight / total_weight / 50) * 50, 100),
        })
    return scaled


def _fallback_experiences(state: TravelState) -> list[dict]:
    attractions = state.get("attractions") or []
    if attractions:
        picked = attractions[:6]
        total_budget = _experiences_budget(state)
        # mild per-item variation (first pick costs a bit more, last a bit
        # less) instead of a flat number, while the set still sums to
        # roughly the traveller's real experiences budget
        n = len(picked)
        weights = [1.25 - (i * 0.5 / max(n - 1, 1)) for i in range(n)] if n > 1 else [1.0]
        total_weight = sum(weights)
        return [
            {
                "name": a.get("title", "Local experience"),
                "description": (a.get("content", "") or "")[:100],
                "duration": "2-3 hours",
                "estimated_cost": max(round(total_budget * w / total_weight / 50) * 50, 100),
                "category": "attraction"
            }
            for a, w in zip(picked, weights)
        ]
    return _scaled_generic_experiences(state)


def _extract_hotel_names(state: TravelState) -> list[dict]:
    """LLM hotel-name extraction. Returns [] on any failure (caller falls back)."""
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
    return json.loads(content.strip())


def _select_top_experiences(state: TravelState) -> list[dict]:
    """LLM experience selection. Returns [] on any failure (caller falls back)."""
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
    result = json.loads(content.strip())
    if not result:
        raise ValueError("LLM returned no experiences")
    return result


def optimiser_node(state: TravelState) -> TravelState:
    """
    Optimiser agent — scores all options using pandas weighted model.
    Extracts real hotel names using LLM (or a deterministic offline fallback
    when no key is configured). Picks top experiences matching user interests.
    Generates price comparison chart.

    The two LLM calls (hotel extraction, experience selection) are
    independent of each other, so — when a key is configured — they run
    concurrently instead of back-to-back, roughly halving this node's LLM
    latency.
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

    # 2 & 3 — extract real hotel names + pick top experiences (both LLM calls,
    # skipped entirely in demo mode, run in parallel when not skipped)
    top_hotels = None
    top_experiences = None
    if not settings.demo_mode:
        logger.info("Extracting hotel names + selecting experiences (parallel)...")
        with ThreadPoolExecutor(max_workers=2) as pool:
            hotel_future = pool.submit(_extract_hotel_names, state)
            exp_future = pool.submit(_select_top_experiences, state)

            try:
                top_hotels = hotel_future.result()
            except Exception as e:
                logger.error(f"Hotel extraction: {e}")
                errors.append(f"Hotels (LLM unavailable, used offline fallback): {e}")

            try:
                top_experiences = exp_future.result()
            except Exception as e:
                logger.error(f"Experience selection: {e}")
                errors.append(f"Experiences (LLM unavailable, used offline fallback): {e}")
    else:
        logger.info("Demo mode — skipping LLM hotel/experience extraction")

    if not top_hotels:
        top_hotels = _fallback_hotels(state)
    if not top_experiences:
        top_experiences = _fallback_experiences(state)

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
    state = planner_node(make_initial_state(query))
    print(f"✅ {state['destination']}")

    print("\n🔄 Researcher...")
    state = researcher_node(state)
    print(f"✅ {len(state['flights'])} flights, {len(state['hotels'])} hotels")

    print("\n🔄 Optimiser...")
    state = optimiser_node(state)

    print("\n✅ Top flights:")
    for f in state["top_flights"]:
        print(f"   {f.get('label','')}: {f['airline']} ₹{f['price_per_person']:,}")

    print("\n✅ Top hotels:")
    for h in state["top_hotels"]:
        print(f"   {h.get('name','')} — {h.get('stars','')} — ₹{h.get('price_per_night',0):,}/night")

    print("\n✅ Top experiences:")
    for e in state["top_experiences"]:
        print(f"   {e['name']} — {e['duration']}")

    print(f"\n✅ Chart: {state['score_chart_path']}")
