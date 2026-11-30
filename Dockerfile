# BoltaLedger: one container serves the API and the built web app on port 8000.
#   docker compose up --build          (no .env or secret keys required)

# ---- 1. build the frontend ----
FROM node:20-alpine AS web
WORKDIR /web
COPY frontend/package.json ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- 2. runtime ----
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 \
    BOLTA_STATIC_DIR=/app/frontend/dist \
    BOLTA_DB_PATH=/data/boltaledger.db
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
# edge-tts / gTTS (Telugu & Hindi speech fallback) are in requirements.txt; if either can't be installed the app still works.
RUN pip install -r backend/requirements.txt || \
    (grep -v -i -E "^(edge-tts|gtts)" backend/requirements.txt > /tmp/req-core.txt && pip install -r /tmp/req-core.txt)
COPY backend/ backend/
COPY --from=web /web/dist frontend/dist
RUN useradd --create-home --uid 10001 bolta && mkdir -p /data && chown -R bolta /data /app
USER bolta
VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/capabilities',timeout=4).status==200 else 1)"
WORKDIR /app/backend
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
