# rag/vectorstore.py
"""
RAG trip memory, backed by a local ChromaDB collection.

The ChromaDB client is created lazily (on first use, not at import time)
and every public function catches its own errors. This matters because
ChromaDB's persistent client can fail for environment reasons that have
nothing to do with the app's logic — a read-only or network-mounted data
directory, a locked sqlite file, insufficient disk permissions — and none
of that should ever be able to take down trip planning, which doesn't
depend on memory to function.
"""
import hashlib
import json

from loguru import logger

from config import settings

_client = None
_collection = None


def _get_collection():
    """Lazily create (and cache) the ChromaDB collection. Returns None if
    ChromaDB can't be initialised in this environment — callers treat that
    exactly like 'no memory available yet'."""
    global _client, _collection
    if _collection is not None:
        return _collection

    try:
        import chromadb
        _client = chromadb.PersistentClient(path=settings.chroma_persist_dir)
        _collection = _client.get_or_create_collection("wanderai_trips")
        return _collection
    except Exception as e:
        logger.warning(f"RAG memory unavailable in this environment ({e}) — continuing without it")
        return None


def save_trip(trip_data: dict) -> None:
    """Save a completed trip to ChromaDB memory. Best-effort — never raises."""
    collection = _get_collection()
    if collection is None:
        return
    try:
        trip_id = hashlib.md5(json.dumps(trip_data, sort_keys=True).encode()).hexdigest()
        collection.add(
            documents=[json.dumps(trip_data)],
            ids=[trip_id],
            metadatas=[{"destination": trip_data.get("destination", "")}]
        )
        logger.info(f"Trip saved to memory: {trip_data.get('destination')}")
    except Exception as e:
        logger.warning(f"Could not save trip to memory: {e}")


def get_past_trips(limit: int = 5) -> list[dict]:
    """Retrieve past trips from memory, most recent first. Never raises."""
    collection = _get_collection()
    if collection is None:
        return []
    try:
        results = collection.get()
        trips = []
        for doc in results.get("documents", [])[:limit]:
            try:
                trips.append(json.loads(doc))
            except Exception:
                pass
        return trips
    except Exception as e:
        logger.debug(f"Could not read past trips: {e}")
        return []


def search_similar_trips(destination: str, n_results: int = 3) -> list[dict]:
    """Semantic search for past trips to a similar destination. Never raises."""
    collection = _get_collection()
    if collection is None or not destination:
        return []
    try:
        count = collection.count()
        if count == 0:
            return []
        results = collection.query(
            query_texts=[destination],
            n_results=min(n_results, count)
        )
        trips = []
        for doc in results.get("documents", [[]])[0]:
            try:
                trips.append(json.loads(doc))
            except Exception:
                pass
        return trips
    except Exception as e:
        logger.debug(f"Similar-trip search skipped: {e}")
        return []
