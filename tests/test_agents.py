# tests/test_agents.py
"""
Unit tests for the individual agents. Every test runs in `demo_mode`
(no OpenAI key) so it never depends on network access or a real LLM —
the offline fallback paths ARE the thing being tested, since that's what
keeps WanderAI running when an API is down or unconfigured.
"""
from agents import notifier, optimiser, planner, writer
from graph.state import make_initial_state


# ---------------------------------------------------------------- planner

def test_fallback_plan_extracts_fields_from_structured_ui_query(sample_query):
    state = make_initial_state(sample_query, budget=90000, travellers=2)
    plan = planner._fallback_plan(sample_query, state)

    assert plan["destination"] == "Paris"
    assert plan["origin"] == "Mumbai"
    assert plan["departure_date"] == "2027-03-10"
    assert plan["return_date"] == "2027-03-14"
    assert plan["budget"] == 90000
    assert plan["travellers"] == 2
    assert plan["travel_style"] == "comfort"
    assert "museums" in plan["interests"]
    assert plan["currency_code"] == "EUR"
    assert plan["destination_country"] == "France"
    assert plan["sub_tasks"]  # non-empty


def test_fallback_plan_handles_unrecognised_free_text_query():
    state = make_initial_state("I want a relaxing holiday somewhere warm")
    plan = planner._fallback_plan("I want a relaxing holiday somewhere warm", state)

    # never blows up, always returns a usable plan
    assert plan["destination"]
    assert plan["departure_date"]
    assert plan["return_date"] > plan["departure_date"]
    assert plan["budget"] > 0
    assert plan["travellers"] >= 1
    assert plan["travel_style"] in ("budget", "comfort", "luxury")


def test_planner_node_demo_mode_produces_complete_plan_without_llm(demo_mode, sample_query):
    state = make_initial_state(sample_query, budget=90000, travellers=2, travel_style="comfort")
    result = planner.planner_node(state)

    assert result["destination"] == "Paris"
    assert result["budget_breakdown"]["total"] == 90000
    assert result["exchange_rate"] > 0
    # demo mode skips the LLM call entirely, so there should be no
    # "LLM unavailable" note in errors — only a real failure would add one
    assert not any("LLM" in e for e in result["errors"])


# --------------------------------------------------------------- optimiser

def test_optimiser_falls_back_to_generic_experiences_when_none_found(demo_mode, fake_flights):
    state = make_initial_state(
        "test", destination="Nowhereville", budget=90000, travellers=2,
        flights=fake_flights, attractions=[],
        budget_breakdown={"flights": 50000, "hotel_per_night": 4000, "experiences": 9000},
    )
    result = optimiser.optimiser_node(state)

    assert len(result["top_flights"]) > 0
    assert len(result["top_hotels"]) == 3
    assert len(result["top_experiences"]) == 6  # generic fallback list
    assert all(e.get("name") for e in result["top_experiences"])


def test_optimiser_uses_real_attractions_when_available(demo_mode, fake_flights):
    attractions = [
        {"title": "City Museum", "content": "A wonderful museum in the old town."},
        {"title": "River Cruise", "content": "A relaxing evening cruise."},
    ]
    state = make_initial_state(
        "test", destination="Rivertown", budget=90000, travellers=2,
        flights=fake_flights, attractions=attractions,
        budget_breakdown={"flights": 50000, "hotel_per_night": 4000, "experiences": 9000},
    )
    result = optimiser.optimiser_node(state)
    names = [e["name"] for e in result["top_experiences"]]
    assert "City Museum" in names
    assert "River Cruise" in names


# ------------------------------------------------------------------ writer

def test_fallback_itinerary_covers_every_night_and_key_sections(fake_flights, fake_weather):
    state = make_initial_state(
        "test", destination="Paris, France", origin="Mumbai, India",
        departure_date="2027-03-10", return_date="2027-03-14", travellers=2,
        travel_style="comfort", top_flights=fake_flights,
        top_hotels=[{"name": "Ibis Paris", "stars": "3-star", "price_per_night": 4000, "highlights": "Central"}],
        top_experiences=[
            {"name": "Louvre tour", "description": "Guided visit", "duration": "3 hours", "estimated_cost": 2000},
        ],
        weather=fake_weather,
        budget_breakdown={"total": 90000, "flights": 49500, "hotel": 18000, "hotel_per_night": 4500,
                           "experiences": 10800, "food": 7200, "transport": 2700, "miscellaneous": 1800},
    )
    itinerary = writer._fallback_itinerary(state)

    assert "Paris" in itinerary
    assert "Day 1" in itinerary and "Day 4" in itinerary  # 4 nights, 2027-03-10 -> 2027-03-14
    assert "Ibis Paris" in itinerary
    assert "Louvre tour" in itinerary
    assert "₹90,000" in itinerary
    assert "Practical tips" in itinerary


def test_writer_node_demo_mode_uses_fallback_and_sets_pending_status(demo_mode, fake_flights, fake_weather):
    state = make_initial_state(
        "test", destination="Paris, France", departure_date="2027-03-10", return_date="2027-03-14",
        travellers=2, top_flights=fake_flights, top_hotels=[{"name": "Ibis Paris", "price_per_night": 4000}],
        top_experiences=[], weather=fake_weather,
        budget_breakdown={"total": 90000, "hotel_per_night": 4500},
    )
    result = writer.writer_node(state)

    assert result["itinerary"]
    assert result["hitl_status"] == "pending"
    assert result["itinerary"] == result["report_draft"]


# ----------------------------------------------------------------- notifier

def test_notifier_computes_hotel_amount_from_actual_nights_not_hardcoded(monkeypatch, fake_flights):
    import rag.vectorstore
    monkeypatch.setattr(rag.vectorstore, "save_trip", lambda data: None)

    state = make_initial_state(
        "test", destination="Paris, France", departure_date="2027-03-10", return_date="2027-03-17",  # 7 nights
        travellers=2, itinerary="# Trip\n...",
        top_flights=fake_flights,
        top_hotels=[{"name": "Ibis Paris", "price_per_night": 4000}],
        top_experiences=[{"name": "Louvre tour", "duration": "3 hours", "estimated_cost": 2000}],
    )
    result = notifier.notifier_node(state)

    hotel_booking = next(b for b in result["booking_references"] if b["type"] == "Hotel")
    assert hotel_booking["amount"] == 4000 * 7  # not the old hardcoded * 3
    assert "7 nights" in hotel_booking["details"]
    assert result["hitl_status"] == "approved"
    assert len(result["booking_references"]) == 3  # flight + hotel + 1 experience
