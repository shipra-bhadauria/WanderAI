# rag/embeddings.py
"""
Embedding helpers for the RAG memory layer.

ChromaDB already embeds documents automatically (it ships a default local
sentence-embedding model), so nothing else in the app *needs* this module —
but it's kept as an explicit, swappable seam: pass an OpenAI embedding
function when a key is available for higher-quality semantic search, and
silently fall back to Chroma's built-in default otherwise. This keeps the
RAG layer honest about what it's actually using.
"""
from loguru import logger

from config import settings


def get_embedding_function():
    """
    Return an embedding function for ChromaDB collections.
    Uses OpenAI embeddings when a key is configured (better semantic
    quality); otherwise returns None so the caller can pass nothing and
    let Chroma use its own bundled default embedder — never raises.
    """
    if not settings.has_openai_key:
        logger.debug("No OpenAI key configured — using ChromaDB's default local embedder")
        return None

    try:
        from chromadb.utils import embedding_functions
        return embedding_functions.OpenAIEmbeddingFunction(
            api_key=settings.openai_api_key,
            model_name="text-embedding-3-small",
        )
    except Exception as e:
        logger.warning(f"Could not initialise OpenAI embeddings, using ChromaDB default: {e}")
        return None
