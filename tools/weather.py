# tools/weather.py
import re
import requests
from datetime import datetime, timedelta
from loguru import logger
from config import settings

def get_weather(city: str, days: int = 3, travel_date: str = None) -> list[dict]:
    """
    Get weather for travel dates.
    Within 5 days → live forecast from OpenWeather.
    Future dates → typical weather searched via Tavily.
    """
    logger.info(f"Getting weather for {city} on {travel_date}")

    # decide which source to use
    try:
        travel_dt = datetime.strptime(travel_date, "%Y-%m-%d")
        days_away = (travel_dt - datetime.now()).days
    except:
        travel_dt = datetime.now()
        days_away = 0

    if days_away <= 5:
        return _live_forecast(city, days, travel_dt)
    else:
        return _tavily_weather(city, days, travel_dt)


def _live_forecast(city: str, days: int, travel_dt: datetime) -> list[dict]:
    """Real-time forecast from OpenWeather API."""
    try:
        response = requests.get(
            "http://api.openweathermap.org/data/2.5/forecast",
            params={"q": city, "appid": settings.openweather_api_key, "units": "metric", "cnt": days * 8},
            timeout=10
        )
        data = response.json()

        forecasts, seen = [], []
        for item in data.get("list", []):
            date = item["dt_txt"].split(" ")[0]
            if date not in seen:
                seen.append(date)
                forecasts.append({
                    "date": date,
                    "city": city,
                    "temp_min": round(item["main"]["temp_min"]),
                    "temp_max": round(item["main"]["temp_max"]),
                    "description": item["weather"][0]["description"].title(),
                    "source": "live",
                    "type": "weather"
                })
            if len(forecasts) == days:
                break
        return forecasts

    except Exception as e:
        logger.error(f"Live forecast failed: {e}")
        return _tavily_weather(city, days, travel_dt)


def _tavily_weather(city: str, days: int, travel_dt: datetime) -> list[dict]:
    """Search typical weather for any city in any month via Tavily."""
    month = travel_dt.strftime("%B")
    try:
        response = requests.post(
            "https://api.tavily.com/search",
            json={
                "api_key": settings.tavily_api_key,
                "query": f"average weather {city} {month} temperature celsius",
                "max_results": 3
            },
            timeout=10
        )
        text = " ".join(r.get("content", "") for r in response.json().get("results", []))
        temps = [int(t) for t in re.findall(r'(\d+)\s*°C', text) if 0 <= int(t) <= 50]

        temp_min = min(temps[:6]) if temps else 18
        temp_max = max(temps[:6]) if temps else 28
        description = _describe(temp_max)

    except Exception as e:
        logger.error(f"Tavily weather failed: {e}")
        temp_min, temp_max, description = 18, 28, "Pleasant weather expected"

    return [
        {
            "date": (travel_dt + timedelta(days=i)).strftime("%Y-%m-%d"),
            "city": city,
            "temp_min": temp_min,
            "temp_max": temp_max,
            "description": description,
            "source": "typical_average",
            "note": f"Typical {month} weather — live forecast 5 days before travel",
            "type": "weather"
        }
        for i in range(days)
    ]


def _describe(temp: int) -> str:
    """Convert temperature to human readable description."""
    if temp >= 35: return "Very Hot & Sunny"
    if temp >= 28: return "Warm & Sunny"
    if temp >= 22: return "Pleasant & Mild"
    if temp >= 15: return "Cool & Mild"
    return "Cold & Cloudy"


if __name__ == "__main__":
    city = input("City (e.g. Paris, Rome, Bangkok): ").strip()
    days = int(input("Number of days: ").strip())
    date = input("Travel start date (YYYY-MM-DD): ").strip()

    results = get_weather(city, days, date)
    print(f"\n✅ Weather for {city}:")
    for r in results:
        print(f"  {r['date']} — {r['description']} | {r['temp_min']}°C to {r['temp_max']}°C | {r['source']}")