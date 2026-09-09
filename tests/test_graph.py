# tests/test_graph.py
"""
Integration tests for the LangGraph pipeline itself. Network-touching tools
are monkeypatched to canned responses so the whole graph runs in well under
a second, deterministically, in CI with no API keys or network access —
while still exercising the exact planner -> researcher -> optimiser ->
writer -> hitl -> notifier flow used in production.
"""
import uuid

from graph.state import TravelState, make_initial_state


def test_make_initial_state_covers_every_travel_state_field():
    state = make_initial_state("test query")
    assert set(state.keys()) == set(TravelState.__annotations__.keys())
    assert state["query"] == "test query"
    assert state["errors"] == []
    assert state["hitl_status"] == "pending"


def test_make_initial_state_overrides_apply():
    state = make_initial_state("test", budget=12345, travellers=4, travel_style="luxury")
    assert state["budget"] == 12345
    assert state["travellers"] == 4
    assert state["travel_style"] == "luxury"


def test_build_graph_compiles_with_all_nodes():
    from graph.graph import wanderai_graph
    node_names = set(wanderai_graph.get_graph().nodes.keys())
    for expected in ("planner", "researcher", "optimiser", "writer", "hitl", "notifier"):
        assert expected in node_names


def _stub_research_tools(monkeypatch, fake_flights, fake_weather):
    monkeypatch.setattr("agents.researcher.search_flights", lambda *a, **k: fake_flights)
    monkeypatch.setattr("agents.researcher.search_hotels", lambda *a, **k: [
        {"title": "Ibis Central Hotel", "content": "Great budget option"},
    ])
    monkeypatch.setattr("agents.researcher.get_weather", lambda *a, **k: fake_weather)
    monkeypatch.setattr("agents.researcher.search_experiences", lambda *a, **k: [
        {"title": "City Museum", "content": "A must-see museum", "url": "https://example.com"},
    ])
    monkeypatch.setattr("agents.researcher.search_visa_info", lambda *a, **k: [
        {"title": "Visa info", "content": "Visa on arrival for Indian passport holders.", "url": "https://example.com"},
    ])
    monkeypatch.setattr("agents.researcher.get_distance", lambda *a, **k: {
        "origin": "a", "destination": "b", "distance_km": 20, "duration_minutes": 30,
        "duration_text": "30 min", "type": "distance", "source": "live",
    })


def test_full_pipeline_runs_to_hitl_interrupt_offline(demo_mode, monkeypatch, sample_query, fake_flights, fake_weather):
    _stub_research_tools(monkeypatch, fake_flights, fake_weather)

    from graph.graph import wanderai_graph

    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    initial_state = make_initial_state(sample_query, budget=90000, travellers=2,
                                        travel_style="comfort", interests=["museums", "local food"])

    for _event in wanderai_graph.stream(initial_state, config):
        pass

    state = wanderai_graph.get_state(config)
    assert state.next == ("hitl",)

    v = state.values
    assert v["destination"] == "Paris"
    assert v["budget_breakdown"]["total"] == 90000
    assert len(v["top_flights"]) > 0
    assert len(v["top_hotels"]) > 0
    assert len(v["top_experiences"]) > 0
    assert v["itinerary"]
    # every tool call was stubbed successfully, so there should be no
    # tool-failure errors recorded (LLM notes are fine/expected in demo mode... but demo mode skips LLM entirely too)
    assert v["errors"] == []


def test_pipeline_resumes_after_approval_and_generates_bookings(demo_mode, monkeypatch, sample_query, fake_flights, fake_weather):
    _stub_research_tools(monkeypatch, fake_flights, fake_weather)
    import rag.vectorstore
    monkeypatch.setattr(rag.vectorstore, "save_trip", lambda data: None)

    from graph.graph import wanderai_graph

    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    initial_state = make_initial_state(sample_query, budget=90000, travellers=2, travel_style="comfort")

    for _event in wanderai_graph.stream(initial_state, config):
        pass

    v = wanderai_graph.get_state(config).values
    sel_flight = v["top_flights"][0]
    sel_hotel = v["top_hotels"][0]

    wanderai_graph.update_state(config, {
        "hitl_status": "approved", "human_feedback": "",
        "top_flights": [sel_flight], "top_hotels": [sel_hotel],
    }, as_node="hitl")

    for _event in wanderai_graph.stream(None, config):
        pass

    final = wanderai_graph.get_state(config).values
    assert final["hitl_status"] == "approved"
    assert len(final["booking_references"]) >= 2
    assert any(b["type"] == "Flight" for b in final["booking_references"])
    assert any(b["type"] == "Hotel" for b in final["booking_references"])
    assert final["final_report"]


def test_revise_loop_routes_back_to_writer_not_researcher(demo_mode, monkeypatch, sample_query, fake_flights, fake_weather):
    _stub_research_tools(monkeypatch, fake_flights, fake_weather)

    from graph.graph import wanderai_graph

    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    initial_state = make_initial_state(sample_query, budget=90000, travellers=2, travel_style="comfort")

    for _event in wanderai_graph.stream(initial_state, config):
        pass
    assert wanderai_graph.get_state(config).values["itinerary"]

    wanderai_graph.update_state(config, {
        "hitl_status": "revise", "human_feedback": "add more food recommendations",
    }, as_node="hitl")

    seen_nodes = []
    for event in wanderai_graph.stream(None, config):
        seen_nodes.extend(event.keys())

    assert "writer" in seen_nodes
    assert "researcher" not in seen_nodes  # revise should NOT re-run research
    state = wanderai_graph.get_state(config)
    assert state.next == ("hitl",)
    assert state.values["itinerary"]  # regenerated, not necessarily different text in demo mode
