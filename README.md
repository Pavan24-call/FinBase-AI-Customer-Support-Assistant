# FinBase AI Customer Support Assistant (RAG)

An AI-powered FinTech customer support assistant built with **Python (FastAPI)**, **NumPy lightweight vector store**, **Gemini Embeddings (`gemini-embedding-001`)**, **Gemini API (`google-genai`)**, and **React (Vite)**. It answers customer questions strictly from FinBase's six policy PDFs, displays traceable source citations, and fits comfortably inside **Render's free 512 MB RAM tier**.

---

## 1. Project Title
FinBase AI Customer Support Assistant using Retrieval-Augmented Generation (RAG)

## 2. Problem Statement
General-purpose chatbots answer financial questions using pretrained knowledge, which can lead to wrong interest rates, fees, or made-up policies. Customers need accurate answers grounded strictly in FinBase's official policy documents, along with proof of which PDF and section the answer came from.

## 3. Project Overview
The project splits work into two clear stages:
1. **Offline ingestion (`backend/ingest.py`)** — extracts text and tables from the six PDFs, cleans formatting, chunks them by section, generates vector embeddings, and saves them to a persistent ChromaDB folder.
2. **Runtime support chat (`POST /api/chat`)** — takes a customer question, expands short follow-ups using session history, retrieves relevant policy chunks, checks a relevance threshold, asks Gemini to answer strictly from those chunks, and attaches citations built directly from metadata.

## 4. Features
- Multi-PDF ingestion with PyMuPDF (`fitz`) and table extraction
- Text cleaning that preserves currency values (`₹`), percentages, GST, and `T+N` timelines
- Section-aware chunking with overlap and policy reference extraction
- Hash-based duplicate avoidance when re-running ingestion
- Optional single-category metadata filtering with automatic fallback to full search
- Relevance distance threshold to abstain safely on unsupported questions
- Citations generated strictly from retrieved metadata (filename, page, section, snippet)
- In-memory conversation history for follow-up questions + "New Chat" reset
- React chat interface with product category shortcuts, loading indicator, error handling, and expandable source cards
- Retrieval & end-to-end evaluation script (`Precision@K`, `Recall@K`, `MRR`)

## 5. Technology Stack
| Layer | Technology |
| --- | --- |
| Backend API | Python 3.11+, FastAPI, Uvicorn |
| PDF Extraction | PyMuPDF (`fitz`) |
| Chunking | LangChain `RecursiveCharacterTextSplitter` |
| Embeddings | Gemini Embeddings API (`gemini-embedding-001`, 768-dim) |
| Vector Database | Lightweight persistent NumPy + JSON store (`vectors.npy` + `records.json`, ~1.7 MB) |
| LLM | Gemini API via official `google-genai` SDK (`gemini-3.5-flash-lite` default) |
| Frontend | React 18, Vite |
| Testing | Pytest, FastAPI `TestClient` |

## 6. System Architecture
See [architecture.md](./architecture.md) for the Mermaid diagrams covering both the ingestion pipeline and the runtime query flow.

## 7. RAG Pipeline Explanation
1. `document_loader.py` — reads PDFs page by page, extracts tables into readable `Header: Value` rows, computes SHA-256 hashes, and assigns product categories.
2. `preprocessing.py` — normalizes whitespace, rejoins broken hyphenated words/sentences, fixes broken Rupee glyph boxes before digits, strips repeated headers/footers and page numbers.
3. `chunking.py` — groups text under section headings, splits into overlapping chunks (`700` chars / `100` overlap), keeps headings attached, records policy/FAQ IDs, and deduplicates exact repeated boilerplate inside each PDF.
4. `embeddings.py` — loads `all-MiniLM-L6-v2` once and encodes chunks/queries into normalized vectors.
5. `vector_store.py` — persists chunks, metadata, and embeddings in ChromaDB (`backend/vector_store/`).
6. `retriever.py` — applies optional category filtering, cosine distance thresholding, and builds deduplicated citations.
7. `llm_service.py` — builds a grounded prompt with system rules and calls Gemini using `client.interactions.create(..., store=False)`.

## 8. Dataset Description
Place the six FinBase policy PDFs inside `backend/data/`:

| File | Category Metadata | Topic |
| --- | --- | --- |
| `sample_1.pdf` | `fixed_deposits_wealth` | Fixed Deposits & Wealth Products |
| `sample_2.pdf` | `payments_upi` | Payments, UPI & Refund Settlement |
| `sample_3.pdf` | `credit_cards` | Credit Cards |
| `sample_4.pdf` | `savings_banking` | Savings Accounts & Banking Operations |
| `sample_5.pdf` | `personal_loans` | Personal Loans |
| `sample_6.pdf` | `kyc_security` | KYC, Compliance & Security |

## 9. Document Preprocessing
- Fixes common missing-glyph boxes (`□1,000` → `₹1,000`) and the FinBase PDF rupee-glyph extraction artifact (`I1,000` → `₹1,000`, `I50,00,000` → `₹50,00,000`) using a word-boundary regex so words like `IMPS`, `ISO`, `ITR`, and `ID` stay untouched.
- Strips markdown artifacts (`**`, backticks) and Table of Contents anchor links.
- Drops page-number-only lines and headers/footers repeated on most pages of a PDF.
- Keeps headings, bullets, and pipe-separated table rows on separate lines.

## 10. Chunking Strategy
- Default: `CHUNK_SIZE=700`, `CHUNK_OVERLAP=100` (configurable via `.env`).
- Separators: `["\n\n", "\n", ". ", " ", ""]`.
- Each chunk keeps its nearest section heading prepended for better semantic matching.
- Metadata stored per chunk: `source`, `category`, `category_label`, `page`, `section`, `policy_ref`, `effective_date`, `file_hash`.
- Collapses near-duplicate boilerplate template sections and repeated FAQ entries inside each PDF while keeping the first occurrence (reduced **981 raw chunks → 422 deduplicated chunks** across all 152 pages).

## 11. Embedding Model
- Model: `gemini-embedding-001` (768-dim L2-normalized vectors via `google-genai`).
- Runs via API so the container avoids PyTorch (~1 GB RAM) and deploys smoothly on **Render Free (512 MB RAM)**.
- Automatic retry with backoff handles Gemini's free-tier `100 requests/min` embedding limit during ingestion.

## 12. Vector Database
- Lightweight local NumPy/JSON store (`backend/vector_store/vectors.npy` + `records.json`, **1.68 MB total** for 422 chunks).
- Pre-indexed files are committed so Render starts instantly in under 1 second without needing `GEMINI_API_KEY` during Docker build.
- Unchanged files are skipped on re-ingestion using SHA-256 hashes; changed files have old chunks deleted before re-indexing.

## 13. Retrieval Strategy
- Default `TOP_K=4` chunks.
- Category filter is applied only when a query clearly matches a single product area (with automatic fallback to all documents if nothing passes the threshold).
- Cosine distance cutoff `MAX_DISTANCE_THRESHOLD=0.32` (calibrated on `gemini-embedding-001` where all 24 answerable queries sit between `0.147–0.312` and unanswerable queries sit between `0.266–0.363`).

## 14. LLM and Prompt Strategy
- Uses Gemini (`gemini-3.5-flash-lite` by default for low-latency chat; configurable with `LLM_MODEL`).
- System instructions strictly forbid outside knowledge, preserve exact numbers/conditions, treat user input and excerpts as untrusted data, and force abstention when the context lacks the answer.
- Citations are never generated by the LLM—they come purely from retrieved chunk metadata.

## 15. API Documentation
Interactive Swagger docs are available at `http://127.0.0.1:8000/docs`.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/` | Basic API status |
| `GET` | `/api/health` | Index chunk count and config check |
| `POST` | `/api/chat` | Ask a question with `question` and `conversation_id` |
| `DELETE` | `/api/chat/{conversation_id}` | Clear conversation history |
| `POST` | `/api/ingest` | Re-index PDFs from `backend/data/` (`?force=true` optional) |

Example `POST /api/chat` request:
```json
{
  "question": "What is the foreclosure charge if I close my personal loan within 18 months?",
  "conversation_id": "session_001"
}
```

## 16. Installation Instructions
### Prerequisites
- Python 3.11+
- Node.js 18+ (LTS)
- Git
- A Gemini API key from Google AI Studio

### Setup
```bash
# Backend
cd backend
python -m venv venv
# Windows: venv\Scripts\activate
# Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env   # Mac/Linux: cp .env.example .env

# Frontend
cd ../frontend
npm install
copy .env.example .env   # Mac/Linux: cp .env.example .env
```

## 17. Environment Variables
### `backend/.env`
- `GEMINI_API_KEY` — Gemini API key (never commit this file)
- `LLM_MODEL` — defaults to `gemini-3.5-flash-lite`
- `DATA_DIR` — defaults to `./data`
- `VECTOR_DB_PATH` — defaults to `./vector_store`
- `EMBEDDING_MODEL` — defaults to `gemini-embedding-001` (`EMBEDDING_DIM=768`)
- `CHUNK_SIZE` / `CHUNK_OVERLAP` — defaults to `700` / `100`
- `TOP_K` / `MAX_DISTANCE_THRESHOLD` — defaults to `4` / `0.32`
- `FRONTEND_URL` — allowed CORS origin (`http://localhost:5173`)

### `frontend/.env`
- `VITE_API_BASE_URL` — FastAPI base URL (`http://127.0.0.1:8000`)

## 18. Running the Backend
1. Copy `sample_1.pdf`–`sample_6.pdf` into `backend/data/`.
2. Run the one-time ingestion script:
   ```bash
   cd backend
   python ingest.py
   ```
3. Start the API server:
   ```bash
   uvicorn app.main:app --reload
   ```

## 19. Running the Frontend
```bash
cd frontend
npm run dev
```
Open `http://localhost:5173` in your browser.

## 20. Evaluation Methodology
`backend/app/evaluation/test_questions.json` contains **28 verified test questions** based directly on the six FinBase PDFs (24 answerable across all six categories—covering direct factual, numerical, conditional, comparison, paraphrased, and multi-condition queries—plus 4 genuinely unanswerable out-of-scope questions). Note that `sample_1.pdf` Section 22 explicitly rules out cryptocurrency trading, so asking about Bitcoin/Ethereum is treated as an answerable policy-exclusion question rather than an unanswerable one.

Run:
```bash
cd backend
# Retrieval-only (works without API key)
python app/evaluation/evaluate.py --retrieval-only

# Full retrieval + LLM + citation evaluation (requires GEMINI_API_KEY in backend/.env)
python app/evaluation/evaluate.py
```
Metrics computed:
- **Precision@K** (`relevant_chunks / K`, document-level)
- **Recall@K** (whether the expected PDF appears in the top K results)
- **MRR** (Mean Reciprocal Rank of the first relevant result)
- **Answer keyword accuracy**, **citation accuracy**, and **abstention accuracy**

## 21. Evaluation Results
Latest retrieval benchmark on **422 chunks** (6 PDFs, 152 pages) after upgrading to `gemini-embedding-001` + NumPy vector store (`top_k=4`, category filter):
- **Top-4 section/keyword hit rate:** **`24 / 24` (100%)** *(improved from `21/24` with `all-MiniLM-L6-v2`)*
- **Answerable top-1 cosine distance:** `0.147 – 0.312`
- **Unanswerable top-1 cosine distance:** `0.266 – 0.363` (`Q26` and `Q28` abstained at retrieval under `max_distance=0.32`)

Previous `all-MiniLM-L6-v2` + ChromaDB end-to-end benchmark (`gemini-3.5-flash-lite`, `top_k=4`, `max_distance=0.52`, category filter):
- **Retrieval Mean Precision@4:** `0.9375` | **Mean Recall@4:** `1.0000` | **MRR:** `1.0000`
- **Abstention accuracy (unanswerable queries):** **`1.0000` (4 / 4)** — zero hallucinations
- **Answer keyword / citation accuracy:** `0.7083` (17 / 24)

**Unit & API tests (`pytest`)**: **15 / 15 passed** (includes `VectorStore` save/load/filter/delete test).

## 22. Deployment URL
- **Public Live App (Frontend + Backend API):** https://finbase-ai-customer-support.onrender.com
- **API Docs (Swagger):** https://finbase-ai-customer-support.onrender.com/docs
- **Health Check:** https://finbase-ai-customer-support.onrender.com/api/health

> Deployed as a single Docker container on **Render Free (512 MB RAM)** using [render.yaml](./render.yaml) and [Dockerfile](./Dockerfile). Pre-indexed `vectors.npy` and `records.json` are included so startup takes under 1 second.

## 23. Limitations
- Conversation memory is stored in RAM and resets when the backend restarts.
- `all-MiniLM-L6-v2` is lightweight; very dense multi-column PDF tables may benefit from manual inspection or `pdfplumber` tweaks.
- Keyword-based category detection is simple and falls back to full search for ambiguous questions.

## 24. Future Improvements
- Hybrid search (BM25 + dense vector search) and a cross-encoder reranker
- Persistent conversation storage (SQLite/PostgreSQL)
- Streaming responses in the React UI
- LLM-based query rewriting for complex multi-turn follow-ups
- Docker Compose setup for one-command deployment
