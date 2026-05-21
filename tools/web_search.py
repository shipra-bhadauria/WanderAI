# tools/web_search.py
import requests
from loguru import logger
from config import settings

def search_web(query: str, max_results: int = 5) -> list[dict]:
    """
    Search the web using Tavily API.
    Used for hotels, experiences, attractions, visa info, restaurants.
    """
    logger.info(f"Web search: '{query}'")

    try:
        response = requests.post(
            "https://api.tavily.com/search",
            json={
                "api_key": settings.tavily_api_key,
                "query": query,
                "max_results": max_results,
                "search_depth": "advanced"
            },
            timeout=10
        )
        data = response.json()

        results = []
        for r in data.get("results", []):
            results.append({
                "title": r.get("title", ""),
                "content": r.get("content", ""),
                "url": r.get("url", ""),
                "score": r.get("score", 0.0),
                "type": "web_result"
            })

        logger.info(f"Found {len(results)} results")
        return results

    except Exception as e:
        logger.error(f"Web search failed: {e}")
        return []


def search_hotels(city: str, budget_per_night: float, style: str = "comfort") -> list[dict]:
    """Search specific hotel names in a city."""
    
    # search for specific named hotels not articles
    style_map = {
        "budget":  "budget hotels under $50",
        "comfort": "3 star 4 star hotels",
        "luxury":  "5 star luxury hotels"
    }
    style_term = style_map.get(style, "3 star hotels")
    
    # multiple targeted searches to get real hotel names
    queries = [
        f"Marriott Hilton Hyatt IHG hotels in {city}",
        f"best {style_term} in {city} with names and prices",
        f"popular hotels to stay in {city} {style} travellers"
    ]
    
    all_results = []
    for query in queries:
        results = search_web(query, max_results=3)
        all_results.extend(results)
    
    return all_results[:6]


def search_experiences(city: str, interests: list[str]) -> list[dict]:
    """Search experiences and attractions matching user interests."""
    interests_str = ", ".join(interests)
    query = f"best things to do in {city} for {interests_str} tourists 2025"
    return search_web(query, max_results=5)


def search_visa_info(destination: str, passport: str = "Indian") -> list[dict]:
    """Search visa requirements for destination."""
    query = f"visa requirements for {destination} for {passport} passport holders 2025"
    return search_web(query, max_results=3)


def search_restaurants(city: str, cuisine: str = "local") -> list[dict]:
    """Search top restaurants in city."""
    query = f"best {cuisine} restaurants in {city} highly rated 2025"
    return search_web(query, max_results=5)


if __name__ == "__main__":
    city = input("Enter city (e.g. Paris): ").strip()
    interests = input("Enter interests (e.g. museums, food, hiking): ").strip().split(",")

    print("\n--- Experiences ---")
    results = search_experiences(city, interests)
    for r in results:
        print(f"  {r['title']}")
        print(f"  {r['content'][:100]}...")

    print("\n--- Visa Info ---")
    visa = search_visa_info(city)
    for r in visa:
        print(f"  {r['title']}")