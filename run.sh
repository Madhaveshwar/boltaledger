#!/usr/bin/env bash
# Build the frontend (if needed) and serve everything on http://localhost:8000
set -e
cd "$(dirname "$0")/frontend"
[ -d node_modules ] || npm install
npm run build
cd ../backend
python3 -m pip install -q -r requirements.txt 2>/dev/null || {
  # optional Telugu/Hindi speech packages failed to install: keep the core app working without them
  grep -v -i -E '^(edge-tts|gtts)' requirements.txt > /tmp/bolta-req-core.txt && python3 -m pip install -q -r /tmp/bolta-req-core.txt 2>/dev/null || true
}
exec python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000
