# tests/test_eval_harness.py
"""
A fast, fully-stubbed regression check for the eval harness itself — the
full eval/eval_harness.py script is meant to be run manually (it exercises
real tool calls / API keys when available), but this makes sure the
scoring logic and the pipeline it drives don't silently break in CI.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "eval"))
import eval_harness  # noqa: E402


def test_eval_case_passes_offline(demo_mode, monkeypatch, fake_flights, fake_weather):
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

    result = eval_harness.run_case(eval_harness.CASES[0])

    assert result["ok"] is True, result.get("notes") or result.get("exception")
    assert result["reached_hitl"] is True
    assert result["budget_adheres"] is True
    assert result["booking_references"] > 0
