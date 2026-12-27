"""Retrieve the most relevant knowledge-base chunks for a customer question."""

import re
from typing import List, Dict, Any, Optional

from app.config import TOP_K, MAX_DISTANCE_THRESHOLD
from app.services.embeddings import embed_query
from app.services.vector_store import VectorStore

# Simple keyword hints for optional category filtering.
# Filtering is only applied when a query clearly matches ONE category.
CATEGORY_KEYWORDS = {
    "fixed_deposits_wealth": [
        "fixed deposit", "fd ", "fds", "senior citizen", "premature", "tds",
        "form 15g", "form 15h", "mutual fund", "sip", "digital gold",
        "crypto", "bitcoin", "ethereum", "agricultural farmland", "intraday",
    ],
    "payments_upi": [
        "upi", "auto-reversal", "pin reset", "failed transaction", "npci",
        "chargeback", "provisional credit", "cooling period", "u69", "u16", "u30",
    ],
    "credit_cards": [
        "credit card", "cashback", "joining fee", "annual fee", "reward point",
        "neo ", "luxe", "metal card", "grace period", "minimum amount due",
        "foreign currency markup", "lounge",
    ],
    "savings_banking": [
        "savings account", "zero balance", "minimum average balance", "mab",
        "atm charge", "atm withdrawal", "neft", "rtgs", "imps", "debit card",
    ],
    "personal_loans": [
        "personal loan", "foreclosure", "prepayment", "part-prepayment",
        "emi", "cibil", "apr", "processing fee", "noc", "bounce charge",
    ],
    "kyc_security": [
        "kyc", "video kyc", "aadhaar", "pan card", "fraud", "phishing",
        "re-kyc", "ovd", "dormant", "inactive account", "helpline", "freeze all cards", "2fa",
    ],
}

_store: Optional[VectorStore] = None


def get_vector_store() -> VectorStore:
    """Return a shared VectorStore instance."""
    global _store
    if _store is None:
        _store = VectorStore()
    return _store


def detect_category(query: str) -> Optional[str]:
    """Return a category name only when the query unambiguously matches one product area."""
    lowered = f" {query.lower().strip()} "
    matched = []
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(keyword in lowered for keyword in keywords):
            matched.append(category)

    return matched[0] if len(matched) == 1 else None


def retrieve_chunks(
    query: str,
    top_k: int = TOP_K,
    max_distance: float = MAX_DISTANCE_THRESHOLD,
    use_category_filter: bool = True,
    vector_store: Optional[VectorStore] = None,
) -> List[Dict[str, Any]]:
    """Search the vector database and keep only chunks within the relevance threshold."""
    clean_query = re.sub(r"\s+", " ", query).strip()
    if not clean_query:
        return []

    store = vector_store or get_vector_store()
    if store.count() == 0:
        return []

    query_embedding = embed_query(clean_query)
    category_filter = detect_category(clean_query) if use_category_filter else None

    matches = store.search(
        query_embedding=query_embedding,
        top_k=top_k,
        category_filter=category_filter,
    )

    # If a category filter returned nothing relevant, fall back to searching all docs
    filtered = [m for m in matches if m["distance"] <= max_distance]
    if not filtered and category_filter:
        matches = store.search(
            query_embedding=query_embedding,
            top_k=top_k,
            category_filter=None,
        )
        filtered = [m for m in matches if m["distance"] <= max_distance]

    return filtered


def build_citations(chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Build deduplicated source citations directly from actual retrieved chunk metadata."""
    citations: List[Dict[str, Any]] = []
    seen = set()

    for chunk in chunks:
        meta = chunk.get("metadata", {})
        document = meta.get("source", "unknown")
        page = meta.get("page", 0)
        section = meta.get("section", "General Policy")
        key = (document, page, section)

        if key in seen:
            continue
        seen.add(key)

        snippet = chunk.get("text", "").strip().replace("\n", " ")
        if len(snippet) > 180:
            snippet = snippet[:177].rstrip() + "..."

        citations.append(
            {
                "document": document,
                "category": meta.get("category_label") or meta.get("category", "general"),
                "page": page,
                "section": section,
                "policy_ref": meta.get("policy_ref", ""),
                "score": chunk.get("score", 0.0),
                "snippet": snippet,
            }
        )

    return citations
