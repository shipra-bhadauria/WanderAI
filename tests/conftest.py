# tests/conftest.py
import pytest

from config import settings


@pytest.fixture
def demo_mode(monkeypatch):
    """Force the app into offline demo mode (no OpenAI key) for a test —
    every LLM call is skipped in favour of the deterministic fallback path,
    which keeps tests fast and fully offline."""
    monkeypatch.setattr(settings, "openai_api_key", "")
    assert settings.demo_mode is True
    yield settings


@pytest.fixture
def sample_query():
    return (
        "Go to Paris from Mumbai, depart 2027-03-10 return 2027-03-14, "
        "TOTAL BUDGET IS EXACTLY ₹90000 FOR ALL 2 PEOPLE FOR THE ENTIRE TRIP "
        "INCLUDING FLIGHTS HOTELS FOOD TRANSPORT AND EVERYTHING. "
        "Do not exceed this budget. Allocate realistically. "
        "style comfort, interests: museums, local food"
    )


@pytest.fixture
def fake_flights():
    return [
        {"airline": "Air India", "flight_number": "AI-131", "origin": "BOM", "destination": "CDG",
         "departure_date": "2027-03-10", "departure_time": "01:20", "arrival_time": "10:05",
         "duration": "9h 45m", "stops": 1, "stop_city": "Dubai",
         "price_per_person": 26000, "total_price": 52000, "type": "flight"},
        {"airline": "Emirates", "flight_number": "EK-68", "origin": "BOM", "destination": "CDG",
         "departure_date": "2027-03-10", "departure_time": "03:45", "arrival_time": "13:15",
         "duration": "8h 30m", "stops": 1, "stop_city": "Dubai",
         "price_per_person": 31500, "total_price": 63000, "type": "flight"},
    ]


@pytest.fixture
def fake_weather():
    return [
        {"date": "2027-03-10", "city": "Paris", "temp_min": 8, "temp_max": 14,
         "description": "Cool & Mild", "source": "live", "type": "weather"},
        {"date": "2027-03-11", "city": "Paris", "temp_min": 7, "temp_max": 13,
         "description": "Cool & Mild", "source": "live", "type": "weather"},
    ]
