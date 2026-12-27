# FinBase Customer Support Assistant — Architecture

This document outlines the two main flows of the RAG system: one-time document ingestion and runtime customer query answering.

## 1. Document Ingestion Flow (Run Once via `python ingest.py`)

```mermaid
flowchart LR
    A["Six FinBase PDFs\n(backend/data/sample_1..6.pdf)"] --> B["PyMuPDF Extraction\n(document_loader.py)"]
    B --> C["Cleaning & Table Preservation\n(preprocessing.py)"]
    C --> D["Section-Aware Chunking\n(chunking.py: 700 / 100 overlap)"]
    D --> E["Sentence Transformers\n(all-MiniLM-L6-v2)"]
    E --> F["Persistent ChromaDB\n(backend/vector_store/)"]
```

## 2. Customer Query Flow (`POST /api/chat`)

```mermaid
flowchart TD
    U["Customer (React UI)"] --> API["FastAPI Backend (/api/chat)"]
    API --> M["In-Memory Session History\n(memory.py)"]
    M --> Q["Follow-up Query Rewriter"]
    Q --> EMB["Query Embedding\n(all-MiniLM-L6-v2)"]
    EMB --> RET["ChromaDB Similarity Search\n+ Category Filter + Threshold"]
    RET -->|Below threshold| ABS["Safe Abstention Response\n(no LLM call, no citations)"]
    RET -->|Relevant chunks found| LLM["Gemini API (google-genai)\nGrounded Prompt + System Rules"]
    LLM --> CIT["Attach Citations from\nRetrieved Metadata Only"]
    CIT --> U
```

## 3. Hallucination Safeguards

1. **Relevance threshold** — drops weak matches before calling the LLM.
2. **Strict grounded prompt** — instructs Gemini to answer only from retrieved excerpts and copy figures exactly.
3. **Metadata-only citations** — backend constructs `sources[]` from ChromaDB metadata, never from LLM output.
4. **Prompt injection note** — user messages and PDF excerpts are treated strictly as data.
5. **Hash-based indexing** — avoids duplicate chunks when re-running `ingest.py`.
