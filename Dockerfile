# Stage 1: Build the React frontend with same-origin API requests
FROM node:20-slim AS frontend-builder
WORKDIR /app/frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY frontend/ ./
# Empty VITE_API_BASE_URL makes fetch() call /api/* on the same public origin
ENV VITE_API_BASE_URL=""
RUN npm run build

# Stage 2: Lightweight FastAPI backend + NumPy vector store + embedded React UI (~70 MB RAM)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    SERVE_FRONTEND=true \
    LLM_MODEL=gemini-3.5-flash-lite \
    EMBEDDING_MODEL=gemini-embedding-001

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r backend/requirements.txt

COPY backend/ ./backend/
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

WORKDIR /app/backend

EXPOSE 7860

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
