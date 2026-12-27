"""Central configuration loaded from environment variables (.env)."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Resolve paths relative to backend/ so scripts work from any directory
BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

# Document category mapping for the six FinBase knowledge-base PDFs
DOCUMENT_CATEGORIES = {
    "sample_1.pdf": "fixed_deposits_wealth",
    "sample_2.pdf": "payments_upi",
    "sample_3.pdf": "credit_cards",
    "sample_4.pdf": "savings_banking",
    "sample_5.pdf": "personal_loans",
    "sample_6.pdf": "kyc_security",
}

CATEGORY_LABELS = {
    "fixed_deposits_wealth": "Fixed Deposits & Wealth Products",
    "payments_upi": "Payments, UPI & Refund Settlement",
    "credit_cards": "Credit Cards",
    "savings_banking": "Savings Accounts & Banking Operations",
    "personal_loans": "Personal Loans",
    "kyc_security": "KYC, Compliance & Security",
}

# Paths
def _resolve_path(env_name: str, default_rel: str) -> Path:
    raw = os.getenv(env_name, default_rel)
    path = Path(raw)
    return path if path.is_absolute() else (BACKEND_DIR / path).resolve()


DATA_DIR = _resolve_path("DATA_DIR", "./data")
VECTOR_DB_PATH = _resolve_path("VECTOR_DB_PATH", "./vector_store")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "finbase_knowledge_base")

# Chunking and embeddings (uses Gemini Embeddings API so memory stays under 100 MB)
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "768"))
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "700"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "100"))

# Retrieval settings
TOP_K = int(os.getenv("TOP_K", "4"))
# Cosine distance: 0 means exact match, 1 means orthogonal.
# Chunks with distance above this value are treated as not relevant enough.
MAX_DISTANCE_THRESHOLD = float(os.getenv("MAX_DISTANCE_THRESHOLD", "0.32"))

# LLM settings (supports either GEMINI_API_KEY or LLM_API_KEY)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")

# CORS settings
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS", f"{FRONTEND_URL},http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]

# Standard fallback answer when the knowledge base does not cover a question
ABSTENTION_MESSAGE = (
    "I couldn't find enough information about that in the FinBase knowledge base. "
    "Please contact FinBase customer support for accurate assistance."
)
