# tools/flight_search.py
import random
import requests
from loguru import logger
from config import settings

# realistic price multipliers per airline
AIRLINE_MULTIPLIERS = {
    "Air India":            1.00,
    "IndiGo":               0.92,
    "SpiceJet":             0.88,
    "Emirates":             1.28,
    "Qatar Airways":        1.32,
    "Etihad Airways":       1.22,
    "British Airways":      1.40,
    "Lufthansa":            1.35,
    "Air France":           1.25,
    "KLM":                  1.20,
    "Singapore Airlines":   1.48,
    "Thai Airways":         1.15,
    "Vistara":              1.05,
    "Virgin Atlantic":      1.38,
    "Turkish Airlines":     1.18,
    "Swiss":                1.42,
    "Cathay Pacific":       1.45,
    "Japan Airlines":       1.50,
    "ANA":                  1.52,
    "All Nippon Airways":   1.52,
    "Delta Air Lines":      1.30,
    "United Airlines":      1.28,
    "American Airlines":    1.26,
    "SriLankan Airlines":   1.10,
    "Malindo Air":          0.95,
    "AirAsia":              0.90,
}

# base prices by destination
ROUTE_BASE_PRICES = {
    # Europe
    "CDG": 24000, "LHR": 26000, "FRA": 23000, "AMS": 22000,
    "FCO": 21000, "BCN": 20000, "MAD": 21000, "VIE": 22000,
    "ZRH": 25000, "PRG": 19000, "IST": 18000,
    # Southeast Asia
    "BKK": 8000,  "SIN": 10000, "KUL": 7500,  "HKT": 9000,
    "DPS": 11000, "HAN": 9500,  "SGN": 9000,  "RGN": 8500,
    # East Asia
    "NRT": 22000, "HND": 22000, "ICN": 18000, "PEK": 16000,
    "PVG": 16000, "HKG": 14000, "TPE": 15000,
    # Middle East
    "DXB": 7000,  "DOH": 7500,  "AUH": 7200,
    # Americas
    "JFK": 45000, "LAX": 48000, "ORD": 43000,
    # Australia
    "SYD": 38000, "MEL": 38000,
    # Africa
    "JNB": 28000, "CAI": 15000,
}


def _extract_time(datetime_str: str) -> str:
    """Extract HH:MM from datetime string like 2026-08-15T01:20:00+00:00"""
    if not datetime_str:
        return "TBD"
    try:
        if "T" in datetime_str:
            return datetime_str.split("T")[1][:5]
        elif " " in datetime_str:
            return datetime_str.split(" ")[1][:5]
        return "TBD"
    except:
        return "TBD"


def _estimate_price(destination: str, airline: str, adults: int,
                     target_price_per_person: float = None) -> dict:
    """
    Estimate a realistic, DIFFERENTIATED flight price per airline.

    When the caller supplies target_price_per_person (derived from the
    traveller's own budget — see agents/researcher.py), that figure is the
    anchor: the airline multiplier still spreads prices realistically
    (Emirates/Qatar cost more than IndiGo, etc.) but the *scale* tracks what
    the traveller actually asked to spend, instead of a fixed per-route
    table that ignored their budget entirely. ROUTE_BASE_PRICES is used only
    as a fallback when no budget context is available (e.g. the tool's own
    __main__ CLI, or a $0/unset budget).
    """
    multiplier = AIRLINE_MULTIPLIERS.get(airline, 1.1)
    variation = random.uniform(0.93, 1.07)

    if target_price_per_person and target_price_per_person > 0:
        anchor = target_price_per_person
    else:
        anchor = ROUTE_BASE_PRICES.get(destination, 15000)

    price_per_person = round(anchor * multiplier * variation / 100) * 100
    return {
        "price_per_person": price_per_person,
        "total_price": price_per_person * adults
    }


def _estimate_duration(origin: str, destination: str) -> str:
    """Estimate flight duration based on route."""
    long_haul   = ["CDG","LHR","JFK","LAX","SYD","NRT","HND","ICN","PEK","PVG"]
    medium_haul = ["DXB","DOH","AUH","SIN","HKG","BKK","KUL","DPS"]
    if destination in long_haul:
        return f"{random.randint(9,12)}h {random.choice([0,15,30,45])}m"
    elif destination in medium_haul:
        return f"{random.randint(4,7)}h {random.choice([0,15,30,45])}m"
    else:
        return f"{random.randint(2,4)}h {random.choice([0,15,30,45])}m"


def _get_stop_city(airline: str) -> str:
    """Return typical stop city for each airline."""
    stops = {
        "Emirates":           "Dubai",
        "Qatar Airways":      "Doha",
        "Etihad Airways":     "Abu Dhabi",
        "Singapore Airlines": "Singapore",
        "Thai Airways":       "Bangkok",
        "Turkish Airlines":   "Istanbul",
        "Lufthansa":          "Frankfurt",
        "Air France":         "Paris",
        "KLM":                "Amsterdam",
        "British Airways":    "London",
        "Cathay Pacific":     "Hong Kong",
        "SriLankan Airlines": "Colombo",
        "Malindo Air":        "Kuala Lumpur",
        "AirAsia":            "Kuala Lumpur",
    }
    return stops.get(airline, "Connecting hub")


def search_flights(origin: str, destination: str, departure_date: str, adults: int = 2,
                    target_price_per_person: float = None) -> list[dict]:
    """
    Search for flights using Aviationstack API.
    Returns flight list with realistic differentiated pricing, scaled to the
    traveller's actual flight budget when target_price_per_person is given.
    """
    logger.info(f"Searching flights: {origin} → {destination} on {departure_date}")

    try:
        response = requests.get(
            "http://api.aviationstack.com/v1/flights",
            params={
                "access_key": settings.aviationstack_api_key,
                "dep_iata":   origin,
                "arr_iata":   destination,
                "limit":      8
            },
            timeout=6
        )
        data = response.json()

        if "data" not in data or not data["data"]:
            logger.warning("No flights from API — using mock data")
            return _mock_flights(origin, destination, departure_date, adults, target_price_per_person)

        flights = []
        seen_airlines = []

        for flight in data["data"]:
            airline = flight.get("airline", {}).get("name", "Unknown")

            if airline in seen_airlines:
                continue
            seen_airlines.append(airline)

            pricing = _estimate_price(destination, airline, adults, target_price_per_person)

            # extract proper departure and arrival times
            dep_scheduled = flight.get("departure", {}).get("scheduled", "")
            arr_scheduled = flight.get("arrival", {}).get("scheduled", "")

            flights.append({
                "airline":          airline,
                "flight_number":    flight.get("flight", {}).get("iata", "N/A"),
                "origin":           origin,
                "destination":      destination,
                "departure_date":   departure_date,
                "departure_time":   _extract_time(dep_scheduled),
                "arrival_time":     _extract_time(arr_scheduled),
                "duration":         _estimate_duration(origin, destination),
                "stops":            1,
                "stop_city":        _get_stop_city(airline),
                "price_per_person": pricing["price_per_person"],
                "total_price":      pricing["total_price"],
                "type":             "flight"
            })

            if len(flights) == 5:
                break

        if not flights:
            return _mock_flights(origin, destination, departure_date, adults, target_price_per_person)

        # sort cheapest first
        flights.sort(key=lambda x: x["price_per_person"])
        logger.info(f"Found {len(flights)} flights with differentiated pricing")
        return flights

    except Exception as e:
        logger.error(f"Flight search failed: {e} — using mock")
        return _mock_flights(origin, destination, departure_date, adults, target_price_per_person)


def _mock_flights(origin: str, destination: str, departure_date: str, adults: int,
                   target_price_per_person: float = None) -> list[dict]:
    """Realistic mock flights when API fails or returns empty."""
    mock_airlines = [
        ("Air India",          "AI-131",  "01:20", "10:05"),
        ("Emirates",           "EK-68",   "03:45", "13:15"),
        ("Qatar Airways",      "QR-556",  "22:10", "10:25"),
        ("Vistara",            "UK-019",  "06:30", "16:45"),
        ("Singapore Airlines", "SQ-401",  "09:15", "20:30"),
    ]
    flights = []
    for airline, fn, dep, arr in mock_airlines:
        pricing = _estimate_price(destination, airline, adults, target_price_per_person)
        flights.append({
            "airline":          airline,
            "flight_number":    fn,
            "origin":           origin,
            "destination":      destination,
            "departure_date":   departure_date,
            "departure_time":   dep,
            "arrival_time":     arr,
            "duration":         _estimate_duration(origin, destination),
            "stops":            1,
            "stop_city":        _get_stop_city(airline),
            "price_per_person": pricing["price_per_person"],
            "total_price":      pricing["total_price"],
            "type":             "flight"
        })

    flights.sort(key=lambda x: x["price_per_person"])
    return flights


if __name__ == "__main__":
    origin      = input("Origin airport code (e.g. BOM): ").strip().upper()
    destination = input("Destination airport code (e.g. BKK): ").strip().upper()
    date        = input("Date (YYYY-MM-DD): ").strip()
    adults      = int(input("Travellers: ").strip())

    results = search_flights(origin, destination, date, adults)
    print(f"\n✅ Found {len(results)} flights:")
    for f in results:
        print(f"  {f['airline']:25} {f['flight_number']:8} "
              f"₹{f['price_per_person']:,} pp  "
              f"({f['departure_time']} → {f['arrival_time']}  {f['duration']})")