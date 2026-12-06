# Multi-stage production Dockerfile (Compatible with Render, Hugging Face Spaces, Railway, Fly.io)
FROM node:20-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    LLM_INHERIT_CODEX=false \
    LLM_BASE_URL=https://api.deepseek.com \
    LLM_MODEL=deepseek-flash \
    LLM_WIRE_API=chat \
    LLM_MAX_TOKENS=200000 \
    LLM_TIMEOUT_SECONDS=0 \
    TURN_HARD_TIMEOUT_SECONDS=0

COPY requirements-cloud.txt ./
RUN pip install --no-cache-dir -r requirements-cloud.txt

COPY backend/ ./backend/
COPY knowledge_base/ ./knowledge_base/
COPY scripts/ ./scripts/
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# Ensure writable runtime folders for non-root cloud platforms (e.g. Hugging Face Spaces UID 1000)
# Rebuild hybrid index natively for container's Linux numpy/scikit-learn and verify backend imports cleanly
ENV PYTHONPATH=/app
RUN mkdir -p /app/data /app/logs /app/knowledge_base/index \
    && rm -f /app/knowledge_base/index/hybrid_index_v1.pkl \
    && python scripts/build_index.py \
    && python -c "import backend.main; print('BACKEND_BOOT_OK', backend.main.kb.stats())" \
    && chmod -R 777 /app/data /app/logs /app/knowledge_base/index

EXPOSE 7860
CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
