"""Chat, health, and ingestion API endpoints."""

import logging
import time
from fastapi import APIRouter, HTTPException

from app.config import (
    ABSTENTION_MESSAGE,
    DATA_DIR,
    EMBEDDING_MODEL,
    GEMINI_API_KEY,
    LLM_MODEL,
)
from app.schemas.chat_schema import (
    ChatRequest,
    ChatResponse,
    HealthResponse,
    IngestResponse,
)
from app.services.document_loader import compute_file_hash, load_pdf
from app.services.preprocessing import preprocess_pages
from app.services.chunking import chunk_pages
from app.services.embeddings import embed_texts
from app.services.retriever import build_citations, get_vector_store, retrieve_chunks
from app.services.memory import (
    add_turn,
    clear_history,
    get_history,
    rewrite_follow_up_query,
)
from app.services.llm_service import LLMConfigurationError, generate_grounded_answer

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["FinBase Support"])


@router.get("/health", response_model=HealthResponse)
def health_check():
    """Return service status and current knowledge-base index size."""
    try:
        store = get_vector_store()
        indexed_count = store.count()
    except Exception as exc:
        logger.exception("Vector store health check failed: %s", exc)
        raise HTTPException(status_code=500, detail="Could not access the vector database.")

    return HealthResponse(
        status="ok",
        indexed_chunks=indexed_count,
        embedding_model=EMBEDDING_MODEL,
        llm_model=LLM_MODEL,
        llm_configured=bool(GEMINI_API_KEY),
    )


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    """Answer a customer question using grounded RAG retrieval."""
    start_time = time.time()
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    conversation_id = (request.conversation_id or "default").strip() or "default"

    try:
        store = get_vector_store()
        if store.count() == 0:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Knowledge base is empty. Add sample_1.pdf–sample_6.pdf to backend/data/ "
                    "and run 'python ingest.py' first."
                ),
            )

        history = get_history(conversation_id)
        search_query = rewrite_follow_up_query(question, history)
        chunks = retrieve_chunks(search_query, vector_store=store)

        if not chunks:
            answer = ABSTENTION_MESSAGE
            add_turn(conversation_id, question, answer)
            return ChatResponse(
                answer=answer,
                sources=[],
                grounded=False,
                conversation_id=conversation_id,
                search_query=search_query,
            )

        llm_result = generate_grounded_answer(
            question=question,
            chunks=chunks,
            history=history,
        )

        # Only attach retrieved citations when the answer is actually grounded
        citations = build_citations(chunks) if llm_result["grounded"] else []
        add_turn(conversation_id, question, llm_result["answer"])

        elapsed = round(time.time() - start_time, 2)
        logger.info(
            "Answered query (conv=%s, grounded=%s, chunks=%d, %.2fs)",
            conversation_id,
            llm_result["grounded"],
            len(chunks),
            elapsed,
        )

        return ChatResponse(
            answer=llm_result["answer"],
            sources=citations,
            grounded=llm_result["grounded"],
            conversation_id=conversation_id,
            search_query=search_query,
        )

    except HTTPException:
        raise
    except LLMConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception as exc:
        logger.exception("Error while handling /api/chat: %s", exc)
        raise HTTPException(
            status_code=500,
            detail="Something went wrong while generating your answer. Please try again.",
        )


@router.delete("/chat/{conversation_id}")
def reset_conversation(conversation_id: str):
    """Clear stored conversation history for a chat session."""
    existed = clear_history(conversation_id)
    return {
        "status": "cleared",
        "conversation_id": conversation_id,
        "had_history": existed,
    }


@router.post("/ingest", response_model=IngestResponse)
def ingest_documents(force: bool = False):
    """Index PDFs from backend/data/ into ChromaDB, skipping unchanged files unless force=True."""
    pdf_files = sorted(DATA_DIR.glob("*.pdf"))
    if not pdf_files:
        raise HTTPException(
            status_code=404,
            detail=f"No PDF files found in {DATA_DIR}. Add sample_1.pdf–sample_6.pdf first.",
        )

    store = get_vector_store()
    processed_files = 0
    skipped_files = 0
    total_chunks_added = 0

    for pdf_path in pdf_files:
        file_hash = compute_file_hash(pdf_path)
        existing_hash = store.get_indexed_hash(pdf_path.name)

        if not force and existing_hash == file_hash:
            skipped_files += 1
            continue

        # Remove older chunks for this file before inserting updated ones
        if existing_hash is not None or force:
            store.delete_document(pdf_path.name)

        pages = load_pdf(pdf_path)
        cleaned = preprocess_pages(pages)
        chunks = chunk_pages(cleaned)
        if not chunks:
            skipped_files += 1
            continue

        embeddings = embed_texts([c["text"] for c in chunks])
        store.add_chunks(chunks, embeddings)

        processed_files += 1
        total_chunks_added += len(chunks)

    return IngestResponse(
        status="ok",
        processed_files=processed_files,
        skipped_files=skipped_files,
        total_chunks_added=total_chunks_added,
        total_indexed_chunks=store.count(),
        message="Knowledge-base ingestion completed.",
    )
