# rag/vectorstore.py
import chromadb
import json
from loguru import logger
from config import settings

client = chromadb.PersistentClient(path=settings.chroma_persist_dir)
collection = client.get_or_create_collection("wanderai_trips")


def save_trip(trip_data: dict) -> None:
    """Save a completed trip to ChromaDB memory."""
    import hashlib
    trip_id = hashlib.md5(json.dumps(trip_data).encode()).hexdigest()
    collection.add(
        documents=[json.dumps(trip_data)],
        ids=[trip_id],
        metadatas=[{"destination": trip_data.get("destination", "")}]
    )
    logger.info(f"Trip saved to memory: {trip_data.get('destination')}")


def get_past_trips(limit: int = 5) -> list[dict]:
    """Retrieve past trips from memory."""
    results = collection.get()
    trips = []
    for doc in results.get("documents", [])[:limit]:
        try:
            trips.append(json.loads(doc))
        except:
            pass
    return trips


def search_similar_trips(destination: str) -> list[dict]:
    """Search for similar past trips."""
    try:
        results = collection.query(
            query_texts=[destination],
            n_results=3
        )
        trips = []
        for doc in results.get("documents", [[]])[0]:
            try:
                trips.append(json.loads(doc))
            except:
                pass
        return trips
    except:
        return []