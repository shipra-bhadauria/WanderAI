# tests/test_api.py
"""
API-layer tests using FastAPI's TestClient. Research tools are stubbed the
same way as in test_graph.py so these run fast and offline; the point here
is verifying the HTTP contract (status codes, response shapes, error
handling) that ui/app.py relies on — especially the fields added to
StatusResponse (travellers, destination_country, dates, transport_options)
that the UI reads directly.

/plan and /approve run the pipeline in a FastAPI BackgroundTask so the HTTP
response returns immediately instead of blocking on the full pipeline run
(this is what keeps the UI responsive — see api/routes.py). Starlette's
TestClient executes background tasks as part of the same request/response
cycle, so by the time client.post(...) returns here the background work has
already finished — but we still poll /status in a short bounded loop rather
than assuming that, since it's an implementation detail of the test client,
not a guarantee of the HTTP contract itself.
"""
import time

import pytest
from fastapi.testclient import TestClient


def _poll_until(client, thread_id, done_statuses, max_attempts=50, delay=0.02):
    """Poll GET /status/{thread_id} until pipeline_status is one of
    done_statuses (or max_attempts is reached) and return the final body."""
    body = {}
    for _ in range(max_attempts):
        r = client.get(f"/api/v1/status/{thread_id}")
        assert r.status_code == 200
        body = r.json()
        if body.get("pipeline_status") in done_statuses:
            return body
        time.sleep(delay)
    return body


@pytest.fixture
def client(demo_mode, monkeypatch, fake_flights, fake_weather):
    monkeypatch.setattr("agents.researcher.search_flights", lambda *a, **k: fake_flights)
    monkeypatch.setattr("agents.researcher.search_hotels", lambda *a, **k: [
        {"title": "Ibis Central Hotel", "content": "Great budget option"},
    ])
    monkeypatch.setattr("agents.researcher.get_weather", lambda *a, **k: fake_weather)
    monkeypatch.setattr("agents.researcher.search_experiences", lambda *a, **k: [
        {"title": "City Museum", "content": "A must-see museum", "url": "https://example.com"},
    ])
    monkeypatch.setattr("agents.researcher.search_visa_info", lambda *a, **k: [])
    monkeypatch.setattr("agents.researcher.get_distance", lambda *a, **k: {
        "origin": "a", "destination": "b", "distance_km": 20, "duration_minutes": 30,
        "duration_text": "30 min", "type": "distance", "source": "live",
    })
    import rag.vectorstore
    monkeypatch.setattr(rag.vectorstore, "save_trip", lambda data: None)

    from api.main import app
    from api.routes import sessions
    sessions.clear()  # tests run in-process against a shared module-level dict
    return TestClient(app)


def test_health_reports_demo_mode(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["demo_mode"] is True


def test_status_for_unknown_thread_is_404(client):
    r = client.get("/api/v1/status/does-not-exist")
    assert r.status_code == 404


def test_plan_returns_immediately_with_processing_status(client, sample_query):
    """/plan must never block on the pipeline — it hands back a thread_id
    and a "processing" status right away; the pipeline runs in the
    background and the caller polls /status for the result."""
    r = client.post("/api/v1/plan", json={
        "query": sample_query, "travellers": 2, "budget": 90000,
        "travel_style": "comfort", "interests": ["museums", "local food"],
    })
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "processing"
    assert body["thread_id"]


def test_full_plan_status_approve_flow(client, sample_query):
    r = client.post("/api/v1/plan", json={
        "query": sample_query, "travellers": 2, "budget": 90000,
        "travel_style": "comfort", "interests": ["museums", "local food"],
    })
    assert r.status_code == 200
    thread_id = r.json()["thread_id"]
    assert r.json()["status"] == "processing"

    status = _poll_until(client, thread_id, {"awaiting_approval", "error"})
    assert status["pipeline_status"] == "awaiting_approval"

    # fields the UI depends on that were missing from the original schema
    assert status["destination"] == "Paris"
    assert status["travellers"] == 2
    assert status["destination_country"] == "France"
    assert status["departure_date"] == "2027-03-10"
    assert status["return_date"] == "2027-03-14"
    assert isinstance(status["transport_options"], list)
    assert len(status["top_flights"]) > 0
    assert len(status["top_hotels"]) > 0
    assert status["itinerary"]

    r = client.post("/api/v1/approve", json={
        "thread_id": thread_id, "status": "approved", "feedback": "",
        "selected_flight": status["top_flights"][0],
        "selected_hotel": status["top_hotels"][0],
    })
    assert r.status_code == 200
    assert r.json()["status"] == "processing"

    final = _poll_until(client, thread_id, {"awaiting_approval", "complete", "error"})
    # the booking references the UI's confirmed screen reads directly —
    # generated once, server-side, by the notifier agent
    assert len(final["booking_references"]) >= 2
    refs = [b["reference"] for b in final["booking_references"]]
    assert len(refs) == len(set(refs))  # all unique


def test_approve_for_unknown_thread_is_404(client):
    r = client.post("/api/v1/approve", json={"thread_id": "nope", "status": "approved"})
    assert r.status_code == 404


def test_unhandled_pipeline_error_surfaces_via_status_not_a_crash(client, monkeypatch):
    """/plan and /approve run the pipeline in the background, so an
    unexpected error there can't become an HTTP 500 on the original
    request — the server must still not crash, and the failure must be
    visible on the next /status poll instead of silently vanishing."""
    def boom(*a, **k):
        raise RuntimeError("simulated unexpected failure")

    monkeypatch.setattr("api.routes.wanderai_graph.stream", boom)
    r = client.post("/api/v1/plan", json={"query": "anything", "travellers": 1})
    assert r.status_code == 200
    thread_id = r.json()["thread_id"]
    assert r.json()["status"] == "processing"

    status = _poll_until(client, thread_id, {"awaiting_approval", "error"})
    assert status["pipeline_status"] == "error"
    assert any("simulated unexpected failure" in e for e in status["errors"])
