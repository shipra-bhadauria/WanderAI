# rag/retriever.py
"""
Thin, safe-by-default read layer over the RAG trip memory. Every function
here is best-effort: memory is a nice-to-have personalisation signal, never
a dependency the pipeline can fail on, so every lookup swallows its own
errors and returns an empty/blank result instead of raising.
"""
from loguru import logger


def get_personalisation_note(destination: str) -> str:
    """
    One-line personalised note for `destination` based on trips this user
    has planned before, or "" if there's nothing relevant in memory yet.
    """
    try:
        from rag.vectorstore import search_similar_trips
        similar = search_similar_trips(destination)
        if not similar:
            return ""
        past = similar[0]
        return (
            f"You've planned a similar trip before — {past.get('destination', destination)} "
            f"({past.get('travel_style', 'comfort')} style, {past.get('travellers', '?')} travellers)."
        )
    except Exception as e:
        logger.debug(f"Personalisation lookup skipped: {e}")
        return ""


def recent_trips(limit: int = 5) -> list[dict]:
    """Recently saved trips, most recent first — used for a 'trips you've planned' list."""
    try:
        from rag.vectorstore import get_past_trips
        return get_past_trips(limit)
    except Exception as e:
        logger.debug(f"Recent-trips lookup skipped: {e}")
        return []
