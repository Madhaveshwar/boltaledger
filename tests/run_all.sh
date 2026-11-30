#!/usr/bin/env bash
# Runs every automated BoltaLedger test against a throw-away server + empty database.
#   tests/run_all.sh            # everything
#   tests/run_all.sh backend    # pytest only (no browser/server needed)
#   BASE_URL=http://host:port tests/run_all.sh live   # browser+API tests against a server you already started
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
export PERSIST_EMAIL="persist$(date +%s)@example.com"
MODE="${1:-all}"; PORT="${TEST_PORT:-8765}"; FAILED=()
stop_server() { pkill -f "uvicorn app.main:app --port $PORT" 2>/dev/null; sleep 1; }
step() { echo; echo "=== $1 ==="; }
run()  { local name="$1"; shift; step "$name"; "$@" || FAILED+=("$name"); }

if [ "$MODE" = backend ] || [ "$MODE" = all ]; then
  run "Backend pytest (75 tests)" python3 -m pytest -q
  run "Parser battery (44 phrases, in-process)" python3 tests/api/parser_battery.py
  run "Frontend type-check" bash -c 'cd frontend && npm run -s typecheck'
fi
if [ "$MODE" = all ] || [ "$MODE" = live ]; then
  if [ "$MODE" = all ]; then
    step "Build frontend + start throw-away server on :$PORT"
    (cd frontend && npm run -s build) || { echo "frontend build failed"; exit 1; }
    stop_server   # never reuse a stale server (and its old database) left over from an earlier run
    TMPD="$(mktemp -d)"
    ( cd backend && BOLTA_DB_PATH="$TMPD/test.db" BOLTA_JWT_SECRET="test-secret-test-secret-test-secret-1234" \
        GEMINI_API_KEY= OPENAI_API_KEY= setsid nohup python3 -m uvicorn app.main:app --port "$PORT" >"$TMPD/server.log" 2>&1 & echo $! >"$TMPD/pid" )
    export BASE_URL="http://localhost:$PORT"
    for _ in $(seq 40); do curl -sf "$BASE_URL/api/health" >/dev/null 2>&1 || curl -sf "$BASE_URL/" >/dev/null 2>&1 && break; sleep 0.5; done
    trap stop_server EXIT
  fi
  cd tests/browser
  [ -d node_modules ] || [ -n "$(node -e "try{require.resolve('playwright');console.log(1)}catch(e){}" 2>/dev/null)" ] || npm install --silent
  cd "$ROOT"
  run "API: 44 phrases through live /api/voice/interpret" python3 tests/api/phrases_http.py
  run "Browser: full user journey (e2e)"        node tests/browser/e2e.js
  run "Browser: voice (mocked recognizer/mic)"  node tests/browser/voice_audit.js
  run "Browser: crawl all pages/buttons/widths" node tests/browser/crawl.js
  run "Browser: no overflow at 320/360/390px"   node tests/browser/overflow.js
  if [ "$MODE" = all ]; then   # persistence needs a server restart in the middle
    run "Browser: persistence (create)" node tests/browser/persist.js create
    run "Browser: persistence (after refresh/sign-out)" node tests/browser/persist.js after-signout
    stop_server
    ( cd backend && BOLTA_DB_PATH="$TMPD/test.db" BOLTA_JWT_SECRET="test-secret-test-secret-test-secret-1234" \
        setsid nohup python3 -m uvicorn app.main:app --port "$PORT" >>"$TMPD/server.log" 2>&1 & echo $! >"$TMPD/pid" )
    sleep 3
    run "Browser: persistence (after server restart)" node tests/browser/persist.js after-restart
  fi
fi
echo; if [ ${#FAILED[@]} -eq 0 ]; then echo "ALL TEST STEPS PASSED"; else echo "FAILED STEPS:"; printf ' - %s\n' "${FAILED[@]}"; exit 1; fi
