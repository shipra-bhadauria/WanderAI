# agents/notifier.py
import random
import string
from datetime import datetime

from loguru import logger

from graph.state import TravelState, make_initial_state


def _generate_ref(prefix: str) -> str:
    """Generate a mock booking reference."""
    chars = string.ascii_uppercase + string.digits
    return f"{prefix}-{''.join(random.choices(chars, k=8))}"


def _trip_nights(state: TravelState) -> int:
    try:
        dep = datetime.strptime(state["departure_date"], "%Y-%m-%d")
        ret = datetime.strptime(state["return_date"], "%Y-%m-%d")
        return max((ret - dep).days, 1)
    except Exception:
        return 3


def notifier_node(state: TravelState) -> TravelState:
    """
    Notifier agent — runs after human approves itinerary.
    Generates booking references, saves trip to memory,
    and produces final confirmation summary.
    These booking_references are the single source of truth — the UI reads
    them straight from state instead of re-generating its own.
    """
    logger.info("Notifier agent starting — generating confirmations...")
    nights = _trip_nights(state)

    booking_references = []

    # flight booking
    if state["top_flights"]:
        flight = state["top_flights"][0]
        booking_references.append({
            "type": "Flight",
            "provider": flight.get("airline", "Airline"),
            "details": f"{flight.get('flight_number', 'FL001')} — {state['departure_date']}",
            "reference": _generate_ref("FL"),
            "amount": flight.get("total_price", 0),
            "status": "Confirmed"
        })

    # hotel booking
    if state["top_hotels"]:
        hotel = state["top_hotels"][0]
        booking_references.append({
            "type": "Hotel",
            "provider": hotel.get("title", hotel.get("name", "Hotel")),
            "details": f"{state['departure_date']} → {state['return_date']} ({nights} nights)",
            "reference": _generate_ref("HTL"),
            "amount": hotel.get("price_per_night", 5000) * nights,
            "status": "Confirmed"
        })

    # experience bookings
    for exp in state["top_experiences"][:2]:
        booking_references.append({
            "type": "Experience",
            "provider": exp.get("name", "Experience"),
            "details": exp.get("duration", ""),
            "reference": _generate_ref("EXP"),
            "amount": exp.get("estimated_cost", 2000),
            "status": "Confirmed"
        })

    # save trip to RAG memory
    try:
        from rag.vectorstore import save_trip
        save_trip({
            "destination": state["destination"],
            "dates": f"{state['departure_date']} to {state['return_date']}",
            "budget": state["budget"],
            "travel_style": state["travel_style"],
            "interests": state["interests"],
            "travellers": state["travellers"]
        })
        logger.info("Trip saved to memory")
    except Exception as e:
        logger.warning(f"Could not save to memory: {e}")

    # generate final confirmation summary
    total_booked = sum(b["amount"] for b in booking_references)
    confirmation_time = datetime.now().strftime("%d %b %Y, %I:%M %p")

    final_report = f"""
# ✅ WanderAI — Trip Confirmed!

**Confirmation time:** {confirmation_time}

## 📋 Booking Summary
"""
    for b in booking_references:
        final_report += f"""
### {b['type']} — {b['provider']}
- Reference: `{b['reference']}`
- Details: {b['details']}
- Amount: ₹{b['amount']:,}
- Status: ✅ {b['status']}
"""

    final_report += f"""
---
## 💰 Total Amount: ₹{total_booked:,}

## 🧳 Your Complete Itinerary
{state['itinerary']}

---
## 📝 Important Reminders
- Carry printed copies of all booking references
- Check visa requirements at least 4 weeks before travel
- Get travel insurance before departure
- Inform your bank about international travel
- Download offline maps for your destination
- Save emergency contacts: local police, embassy, hotel

**Have a wonderful trip! 🌍✈️**
"""

    logger.info(f"Notifier done — {len(booking_references)} bookings confirmed")

    return {
        **state,
        "final_report": final_report,
        "booking_references": booking_references,
        "hitl_status": "approved",
        "messages": state.get("messages", []) + [
            {"role": "assistant", "content": f"Trip confirmed — {len(booking_references)} bookings made"}
        ]
    }


if __name__ == "__main__":
    from agents.planner import planner_node
    from agents.researcher import researcher_node
    from agents.optimiser import optimiser_node
    from agents.writer import writer_node

    query = input("Enter your travel request: ").strip()
    state = make_initial_state(query)

    print("\n🔄 Planner..."); state = planner_node(state)
    print(f"✅ {state['destination']}")

    print("\n🔄 Researcher..."); state = researcher_node(state)
    print(f"✅ {len(state['flights'])} flights found")

    print("\n🔄 Optimiser..."); state = optimiser_node(state)
    print("✅ Options scored")

    print("\n🔄 Writer..."); state = writer_node(state)
    print("✅ Itinerary written")

    print("\n🔄 Notifier..."); state = notifier_node(state)

    print("\n✅ Trip confirmed!")
    print("\nBooking references:")
    for b in state["booking_references"]:
        print(f"   {b['type']}: {b['reference']} — ₹{b['amount']:,}")
