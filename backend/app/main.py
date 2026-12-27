"""FastAPI entry point for the FinBase Customer Support Assistant."""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import ALLOWED_ORIGINS
from app.routes.chat import router as chat_router
from app.services.embeddings import get_embedding_model
from app.services.retriever import get_vector_store

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Warm up the embedding model and ChromaDB once so the first user query is fast."""
    try:
        get_vector_store()
        get_embedding_model()
        logger.info("Embedding model and vector store warmed up.")
    except Exception as exc:
        logger.warning("Startup warmup skipped: %s", exc)
    yield


app = FastAPI(
    title="FinBase Customer Support Assistant",
    description="RAG-powered FinTech customer support API grounded in FinBase policy PDFs.",
    version="1.0.0",
    lifespan=lifespan,
)

# Allow the React frontend to communicate with the FastAPI backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router)


@app.get("/")
def home():
    return {
        "message": "FinBase Customer Support Assistant API is running",
        "docs": "/docs",
        "health": "/api/health",
    }
