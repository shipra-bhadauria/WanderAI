# tools/maps.py
import requests
from loguru import logger
from config import settings

def search_places(city: str, category: str, limit: int = 5) -> list[dict]:
    """
    Search for places in a city by category.
    Categories: hotels, restaurants, museums, attractions, airports
    Uses Geoapify Places API.
    """
    logger.info(f"Searching {category} in {city}")

    # category to Geoapify filter mapping
    category_map = {
        "hotels":       "accommodation",
        "restaurants":  "catering.restaurant",
        "museums":      "entertainment.museum",
        "attractions":  "tourism.attraction",
        "airports":     "transport.airport",
        "shopping":     "commercial.shopping_mall",
        "parks":        "leisure.park"
    }

    try:
        # step 1 — geocode the city to get lat/lon
        geo_response = requests.get(
            "https://api.geoapify.com/v1/geocode/search",
            params={
                "text": city,
                "apiKey": settings.geoapify_api_key,
                "type": "city",
                "limit": 1
            },
            timeout=6
        )
        geo_data = geo_response.json()
        coords = geo_data["features"][0]["geometry"]["coordinates"]
        lon, lat = coords[0], coords[1]

        # step 2 — search places near those coordinates
        places_response = requests.get(
            "https://api.geoapify.com/v2/places",
            params={
                "categories": category_map.get(category, "tourism.attraction"),
                "filter": f"circle:{lon},{lat},5000",
                "limit": limit,
                "apiKey": settings.geoapify_api_key
            },
            timeout=6
        )
        places_data = places_response.json()

        places = []
        for feature in places_data.get("features", []):
            props = feature.get("properties", {})
            places.append({
                "name": props.get("name", "Unknown"),
                "category": category,
                "city": city,
                "address": props.get("formatted", "Address unavailable"),
                "lat": feature["geometry"]["coordinates"][1],
                "lon": feature["geometry"]["coordinates"][0],
                "type": "place"
            })

        logger.info(f"Found {len(places)} {category} in {city}")
        return places if places else _mock_places(city, category)

    except Exception as e:
        logger.error(f"Maps search failed: {e}")
        return _mock_places(city, category)


def get_distance(origin: str, destination: str) -> dict:
    """
    Get distance and travel time between two locations.
    """
    logger.info(f"Getting distance: {origin} → {destination}")

    try:
        # geocode both locations
        def geocode(place):
            r = requests.get(
                "https://api.geoapify.com/v1/geocode/search",
                params={"text": place, "apiKey": settings.geoapify_api_key},
                timeout=6
            )
            coords = r.json()["features"][0]["geometry"]["coordinates"]
            return coords[1], coords[0]  # lat, lon

        origin_lat, origin_lon = geocode(origin)
        dest_lat, dest_lon = geocode(destination)

        # get routing info
        route_response = requests.get(
            "https://api.geoapify.com/v1/routing",
            params={
                "waypoints": f"{origin_lat},{origin_lon}|{dest_lat},{dest_lon}",
                "mode": "drive",
                "apiKey": settings.geoapify_api_key
            },
            timeout=6
        )
        route_data = route_response.json()
        props = route_data["features"][0]["properties"]

        distance_km = round(props["distance"] / 1000, 1)
        duration_min = round(props["time"] / 60)

        return {
            "origin": origin,
            "destination": destination,
            "distance_km": distance_km,
            "duration_minutes": duration_min,
            "duration_text": f"{duration_min} min" if duration_min < 60 else f"{duration_min // 60}h {duration_min % 60}min",
            "type": "distance",
            "source": "live",
        }

    except Exception as e:
        logger.warning(f"Distance calculation unavailable ({e}) — using estimate")
        return {
            "origin": origin, "destination": destination,
            "distance_km": 0, "duration_minutes": 30, "duration_text": "~30 min",
            "type": "distance", "source": "estimate",
        }


def _mock_places(city: str, category: str) -> list[dict]:
    """Fallback mock places if API fails or the API key isn't configured."""
    return [
        {"name": f"Top {category.title()} in {city}", "category": category, "city": city, "address": f"{city} city center", "lat": 0.0, "lon": 0.0, "type": "place"},
        {"name": f"Popular {category.title()} {city}", "category": category, "city": city, "address": f"{city} downtown", "lat": 0.0, "lon": 0.0, "type": "place"},
    ]


if __name__ == "__main__":
    city = input("Enter city (e.g. Paris): ").strip()
    category = input("Category (hotels/restaurants/museums/attractions): ").strip()

    places = search_places(city, category)
    print(f"\n✅ {category.title()} in {city}:")
    for p in places:
        print(f"  {p['name']} — {p['address']}")

    print("\n--- Distance test ---")
    origin = input("From (e.g. CDG Airport Paris): ").strip()
    dest = input("To (e.g. Eiffel Tower Paris): ").strip()
    dist = get_distance(origin, dest)
    print(f"\n✅ {dist['origin']} → {dist['destination']}")
    print(f"   Distance: {dist['distance_km']} km — {dist['duration_text']}")
