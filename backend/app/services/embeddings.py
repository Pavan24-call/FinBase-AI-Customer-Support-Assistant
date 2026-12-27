"""Generate vector embeddings using Sentence Transformers (loaded once)."""

import threading
from typing import List

from app.config import EMBEDDING_MODEL

# Keep a single loaded model instance so we don't reload weights on every request
_model = None
_model_lock = threading.Lock()


def get_embedding_model():
    """Lazily load the SentenceTransformer embedding model (thread-safe)."""
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                from sentence_transformers import SentenceTransformer

                _model = SentenceTransformer(EMBEDDING_MODEL)
    return _model


def embed_texts(texts: List[str]) -> List[List[float]]:
    """Generate normalized embeddings for a list of text chunks."""
    if not texts:
        return []
    model = get_embedding_model()
    vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return vectors.tolist()


def embed_query(query: str) -> List[float]:
    """Generate a normalized embedding for a single user query."""
    model = get_embedding_model()
    vector = model.encode(query, normalize_embeddings=True, show_progress_bar=False)
    return vector.tolist()
