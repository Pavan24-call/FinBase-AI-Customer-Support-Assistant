"""FastAPI entry point for the FinBase Customer Support Assistant."""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import ALLOWED_ORIGINS
from app.routes.chat import router as chat_router
from app.services.embeddings import get_embedding_model
from app.services.retriever import get_vector_store

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

# In single-container deployments (e.g., Hugging Face Spaces), set SERVE_FRONTEND=true
# so FastAPI serves the built React app from frontend/dist alongside /api/*.
SERVE_FRONTEND = os.getenv("SERVE_FRONTEND", "false").lower() in ("1", "true", "yes")
FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"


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

if SERVE_FRONTEND and (FRONTEND_DIST / "index.html").is_file():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        dist_root = FRONTEND_DIST.resolve()
        candidate = (dist_root / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(dist_root):
            return FileResponse(candidate)
        return FileResponse(dist_root / "index.html")

else:

    @app.get("/")
    def home():
        return {
            "message": "FinBase Customer Support Assistant API is running",
            "docs": "/docs",
            "health": "/api/health",
        }
