"""Generate normalized text embeddings via the Gemini Embeddings API (lightweight, zero PyTorch)."""

import re
import threading
import time
from typing import List

import numpy as np
from google import genai
from google.genai import types

from app.config import EMBEDDING_DIM, EMBEDDING_MODEL, GEMINI_API_KEY

_client = None
_client_lock = threading.Lock()


def get_embedding_model() -> genai.Client:
    """Return a shared Gemini API client used for embeddings."""
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                if not GEMINI_API_KEY:
                    raise RuntimeError(
                        "GEMINI_API_KEY is not set. Add it to backend/.env to generate embeddings."
                    )
                _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


def _normalize_vector(values: List[float]) -> List[float]:
    """L2-normalize a vector so cosine similarity equals a simple dot product."""
    arr = np.asarray(values, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    if norm > 0.0:
        arr = arr / norm
    return arr.tolist()


def _parse_retry_seconds(error_text: str, default: int = 65) -> int:
    """Read retry delay from a Gemini 429 message if present."""
    match = re.search(r"retry in\s+([0-9.]+)s", error_text, re.IGNORECASE)
    if match:
        return max(5, int(float(match.group(1))) + 3)
    return default


def embed_texts(texts: List[str], batch_size: int = 40) -> List[List[float]]:
    """Generate normalized embeddings for document chunks with free-tier rate-limit handling."""
    if not texts:
        return []

    client = get_embedding_model()
    config = types.EmbedContentConfig(output_dimensionality=EMBEDDING_DIM)
    all_vectors: List[List[float]] = []

    for start in range(0, len(texts), batch_size):
        batch = texts[start : start + batch_size]
        for attempt in range(6):
            try:
                response = client.models.embed_content(
                    model=EMBEDDING_MODEL,
                    contents=batch,
                    config=config,
                )
                for emb in response.embeddings:
                    all_vectors.append(_normalize_vector(emb.values))
                break
            except Exception as exc:
                msg = str(exc)
                if attempt == 5:
                    raise
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                    wait_s = _parse_retry_seconds(msg, default=65)
                    print(f"    (rate limit hit, waiting {wait_s}s before retrying batch...)")
                    time.sleep(wait_s)
                else:
                    time.sleep(3 * (attempt + 1))

        # Small pause keeps requests gentle on free-tier quotas
        if start + batch_size < len(texts):
            time.sleep(2)

    return all_vectors


def embed_query(query: str) -> List[float]:
    """Generate a normalized embedding for a single user question."""
    client = get_embedding_model()
    config = types.EmbedContentConfig(output_dimensionality=EMBEDDING_DIM)
    response = client.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=query,
        config=config,
    )
    return _normalize_vector(response.embeddings[0].values)
