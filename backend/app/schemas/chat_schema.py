"""Pydantic request and response models for the chat API."""

from typing import List, Optional
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(..., description="Customer question about FinBase products or policies.")
    conversation_id: Optional[str] = Field(
        default="default",
        description="Session ID used to keep follow-up conversation context.",
    )


class SourceCitation(BaseModel):
    document: str
    category: str
    page: int
    section: str
    policy_ref: str = ""
    score: float
    snippet: str = ""


class ChatResponse(BaseModel):
    answer: str
    sources: List[SourceCitation]
    grounded: bool
    conversation_id: str
    search_query: str


class HealthResponse(BaseModel):
    status: str
    indexed_chunks: int
    embedding_model: str
    llm_model: str
    llm_configured: bool


class IngestResponse(BaseModel):
    status: str
    processed_files: int
    skipped_files: int
    total_chunks_added: int
    total_indexed_chunks: int
    message: str
