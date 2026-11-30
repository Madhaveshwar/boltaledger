# Tests

| Folder | What | Needs |
|---|---|---|
| `backend/` | 314 pytest tests (+ `test_natural_phrasings.py`: colloquial Telugu/Hindi/Tanglish phrasing; `test_reply_language.py`: native-script replies for every template, `/api/voice/tts`): money (integer paise), ledger, voice interpret→confirm, auth, API, 44-phrase multilingual table, financial safeguards (double confirm, duplicates, reversals, cross-user) | Python deps from `backend/requirements.txt` + pytest |
| `api/parser_battery.py` | Same 44 phrases against the parser directly (no server) | Python |
| `api/phrases_http.py` | 116 phrases (44 regression + natural phrasing; replies checked for script) through a live `/api/voice/interpret` + 3 end-to-end confirms with replay check | Running server |
| `browser/e2e.js` | Full user journey: signup, onboarding, voice, customers, transactions, payments, reports, settings, mobile layouts | Server + Playwright |
| `browser/voice_audit.js` | Voice UI with a scripted SpeechRecognition, fake mic stream, mocked speechSynthesis + fake voices; Telugu/Hindi/Tanglish reply script, device-voice vs server-MP3 vs silent fallback, engine status line | Server + Playwright |
| `browser/crawl.js` | Clicks every safe control on every page at 5 widths; landing sections; forms; 404s; console/network errors | Server + Playwright |
| `browser/overflow.js` | No horizontal scroll at 320/360/390 px on 9 routes | Server + Playwright |
| `browser/persist.js` | Data survives refresh, sign-out/in, server restart (`create` / `after-*` phases) | Server + Playwright |
| `manual/REAL_MICROPHONE_TESTING.md` | Human test script for real mic + Telugu/Tanglish/Hindi/English | A phone/Chrome |
| `run_all.sh` | Runs all of the above against a throw-away server and empty DB | see below |

Browser test setup (once): `cd tests/browser && npm install && npx playwright install chromium`
(or any environment where `require('playwright')` already resolves).

```bash
tests/run_all.sh            # everything (builds frontend, starts temp server on :8765, tears it down)
tests/run_all.sh backend    # pytest + parser battery + TypeScript check; no server/browser
BASE_URL=http://localhost:8000 tests/run_all.sh live   # browser+API tests against a server you started
```
Environment: `TEST_PORT` (default 8765), `BASE_URL`, `SHOT_DIR` (screenshots, default `tests/.artifacts/screenshots`), `PERSIST_EMAIL`.
Tests that sign in as the demo user or save entries write to the DB of the server you point them at: use `run_all.sh`'s throw-away DB, not your real one.
Known harness behaviour: duplicate-guard `409`s are expected when the same entry is saved twice; browser tests are timing-based, so a rare
one-off failure under heavy load is worth one re-run before investigating.
