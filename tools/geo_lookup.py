# tools/geo_lookup.py
"""
Small offline lookup table used as a fallback whenever the LLM that would
normally resolve "city -> country / currency / IATA code" is unavailable
(no API key, network failure, bad JSON, etc). It covers the destinations
the planner's own prompt suggests plus common Indian origin cities, which
is enough to keep the whole pipeline fully functional in demo mode.

Live requests always try the LLM first; this table only kicks in on failure,
so it never overrides a real answer — it just stops the app from crashing
or stalling when no answer is available.
"""

# city (lowercase, no country suffix) -> (country, currency_code, IATA code)
CITY_INFO = {
    "paris":             ("France", "EUR", "CDG"),
    "london":            ("United Kingdom", "GBP", "LHR"),
    "rome":              ("Italy", "EUR", "FCO"),
    "athens":            ("Greece", "EUR", "ATH"),
    "prague":            ("Czech Republic", "CZK", "PRG"),
    "vienna":            ("Austria", "EUR", "VIE"),
    "barcelona":         ("Spain", "EUR", "BCN"),
    "madrid":            ("Spain", "EUR", "MAD"),
    "amsterdam":         ("Netherlands", "EUR", "AMS"),
    "zurich":            ("Switzerland", "CHF", "ZRH"),
    "frankfurt":         ("Germany", "EUR", "FRA"),
    "istanbul":          ("Turkey", "TRY", "IST"),
    "bangkok":           ("Thailand", "THB", "BKK"),
    "chiang mai":        ("Thailand", "THB", "BKK"),
    "phuket":            ("Thailand", "THB", "HKT"),
    "koh samui":         ("Thailand", "THB", "BKK"),
    "ayutthaya":         ("Thailand", "THB", "BKK"),
    "krabi":             ("Thailand", "THB", "HKT"),
    "singapore":         ("Singapore", "SGD", "SIN"),
    "kuala lumpur":      ("Malaysia", "MYR", "KUL"),
    "bali":              ("Indonesia", "IDR", "DPS"),
    "denpasar":          ("Indonesia", "IDR", "DPS"),
    "hanoi":             ("Vietnam", "VND", "HAN"),
    "ho chi minh":       ("Vietnam", "VND", "SGN"),
    "saigon":            ("Vietnam", "VND", "SGN"),
    "tokyo":             ("Japan", "JPY", "NRT"),
    "kyoto":             ("Japan", "JPY", "NRT"),
    "osaka":             ("Japan", "JPY", "NRT"),
    "nara":              ("Japan", "JPY", "NRT"),
    "seoul":             ("South Korea", "KRW", "ICN"),
    "beijing":           ("China", "CNY", "PEK"),
    "shanghai":          ("China", "CNY", "PVG"),
    "hong kong":         ("Hong Kong", "HKD", "HKG"),
    "dubai":             ("United Arab Emirates", "AED", "DXB"),
    "abu dhabi":         ("United Arab Emirates", "AED", "AUH"),
    "doha":              ("Qatar", "QAR", "DOH"),
    "new york":          ("United States", "USD", "JFK"),
    "los angeles":       ("United States", "USD", "LAX"),
    "chicago":           ("United States", "USD", "ORD"),
    "sydney":            ("Australia", "AUD", "SYD"),
    "melbourne":         ("Australia", "AUD", "MEL"),
    "johannesburg":      ("South Africa", "ZAR", "JNB"),
    "cairo":             ("Egypt", "EGP", "CAI"),
    "colombo":           ("Sri Lanka", "LKR", "CMB"),
    "kathmandu":         ("Nepal", "NPR", "KTM"),
    "delhi":             ("India", "INR", "DEL"),
    "new delhi":         ("India", "INR", "DEL"),
    "jaipur":            ("India", "INR", "JAI"),
    "agra":              ("India", "INR", "AGR"),
    "varanasi":          ("India", "INR", "VNS"),
    "mumbai":            ("India", "INR", "BOM"),
    "bangalore":         ("India", "INR", "BLR"),
    "bengaluru":         ("India", "INR", "BLR"),
    "chennai":           ("India", "INR", "MAA"),
    "kolkata":           ("India", "INR", "CCU"),
    "hyderabad":         ("India", "INR", "HYD"),
    "pune":              ("India", "INR", "PNQ"),
    "ahmedabad":         ("India", "INR", "AMD"),
    "kochi":             ("India", "INR", "COK"),
    "goa":               ("India", "INR", "GOI"),
}

DEFAULT_INFO = {"country": "", "currency_code": "USD", "iata": "XXX"}


def lookup_city(name: str) -> dict:
    """
    Best-effort offline lookup for a city name such as "Paris" or
    "Paris, France". Returns {'country', 'currency_code', 'iata'};
    falls back to generic-but-safe values when the city isn't recognised
    so callers never have to special-case a miss.
    """
    if not name:
        return dict(DEFAULT_INFO)

    key = name.split(",")[0].strip().lower()
    if not key:
        return dict(DEFAULT_INFO)

    for candidate, (country, currency, iata) in CITY_INFO.items():
        if candidate in key or key in candidate:
            return {"country": country, "currency_code": currency, "iata": iata}

    return dict(DEFAULT_INFO)
