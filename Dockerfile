# Stage 1: Build the React frontend with same-origin API requests
FROM node:20-slim AS frontend-builder
WORKDIR /app/frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY frontend/ ./
# Empty VITE_API_BASE_URL makes fetch() call /api/* on the same public origin
ENV VITE_API_BASE_URL=""
RUN npm run build

# Stage 2: FastAPI backend + ChromaDB + embedded React dist (port 7860 for HF Spaces)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    SERVE_FRONTEND=true \
    HF_HOME=/app/.cache/huggingface \
    SENTENCE_TRANSFORMERS_HOME=/app/.cache/huggingface \
    LLM_MODEL=gemini-3.5-flash-lite

# Create non-root user (UID 1000 is used by Hugging Face Spaces)
RUN useradd -m -u 1000 appuser

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
# Install CPU-only PyTorch first to keep the Docker image smaller and faster to build
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-cache-dir -r backend/requirements.txt

COPY --chown=appuser:appuser backend/ ./backend/
COPY --from=frontend-builder --chown=appuser:appuser /app/frontend/dist ./frontend/dist

RUN mkdir -p /app/.cache/huggingface /app/backend/vector_store && \
    chown -R appuser:appuser /app

USER appuser
WORKDIR /app/backend

# Pre-download the embedding model and build the ChromaDB index at image build time
RUN python ingest.py

ENV HF_HUB_OFFLINE=1

EXPOSE 7860

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
