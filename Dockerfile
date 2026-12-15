FROM node:22-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN VITE_SITE_URL=http://127.0.0.1:7860/ npm run build

FROM python:3.12-slim AS runtime
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    APP_PUBLIC=true \
    APP_OFFLINE=true \
    APP_DATA_DIR=/app/data \
    LLM_INHERIT_CODEX=false \
    ENABLE_NETWORK_GEOCODE=false \
    ENABLE_NETWORK_WEATHER=false \
    OPENBLAS_NUM_THREADS=1 \
    OMP_NUM_THREADS=1

COPY requirements-web.txt ./
RUN python -m pip install --no-cache-dir -r requirements-web.txt \
    && useradd --uid 1000 --create-home suanmin

COPY LICENSE-Know-your-fate ./
COPY backend/ ./backend/
COPY knowledge_base/ ./knowledge_base/
COPY scripts/build_index.py ./scripts/
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# Build a Linux-native index. Only the state directory is writable at runtime.
RUN mkdir -p /app/data \
    && python scripts/build_index.py \
    && mv /app/knowledge_base/index /app/data/index \
    && chown -R suanmin:suanmin /app/data

USER suanmin
EXPOSE 7860
HEALTHCHECK --start-period=45s --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/api/ready', timeout=4).close()"
CMD ["sh", "-c", "exec uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-7860} --no-access-log"]
