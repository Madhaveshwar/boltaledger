# BoltaLedger — Your Business. Your Voice. Your Ledger.

Voice-first udhaar/ledger app for Indian shopkeepers: landing page, auth + onboarding, dashboard, voice assistant
(English / Hindi / Telugu / Hinglish / Tanglish), customers, transactions, payments + reminders, reports + CSV, settings.

## Setup & run
Requirements: Python 3.11+, Node 18+ (frontend build only).
```bash
cp .env.example backend/.env      # optional for local dev; see "Configuration"
./run.sh                          # builds the frontend, installs backend deps, serves app + API on http://localhost:8000
```
or manually:
```bash
cd frontend && npm install && npm run build      # `npm run watch` while developing
cd ../backend && pip install -r requirements.txt
python3 -m uvicorn app.main:app --port 8000
```
**Demo login:** `demo@boltaledger.app` / `Demo@1234` (or the "Try the demo account" button). It is a shared, public demo account:
set `BOLTA_DEMO_MODE=false` for real deployments. Sample rows are tagged **Sample** and can be cleared in Settings → Your data.
The landing-page demo (`/api/public/demo/*`) is a stateless sandbox that never writes to the database.

### Docker (no .env, no keys needed)
```bash
docker compose up --build        # http://localhost:8000  (demo login below); data lives in the `boltaledger-data` volume
```
`Dockerfile` builds the frontend, installs the backend and serves both on port 8000 as a non-root user; `docker-compose.yml` maps `8000:8000`
and passes optional keys through from your shell / `.env`. (Written and statically checked, but **not built here**: the build sandbox had no Docker daemon.)

## Configuration
All settings are environment variables (or `backend/.env`); `.env.example` documents each one and contains **no secrets**.
`.env` is git-ignored. Keys are read only by the server and never sent to the browser.

## Tests
Everything lives in `tests/` (details and per-script docs: [`tests/README.md`](tests/README.md)).
```bash
python3 -m pytest -q                 # 314 backend tests: money/ledger, voice flow, safeguards, 44 regression phrases, natural Telugu/Hindi phrasing, reply language, TTS (from the project root; `cd backend && python3 -m pytest -q` also works)
cd frontend && npm run typecheck     # TypeScript
tests/run_all.sh                     # EVERYTHING: pytest, parser battery, typecheck, build, live-API 116 phrases (44 regression + natural phrasings, reply must be in the chosen script),
                                     #   browser e2e / voice / crawl / mobile-overflow / persistence (throw-away server + DB)
tests/run_all.sh backend             # no server or browser needed
```
Browser tests need Playwright + Chromium once: `cd tests/browser && npm install && npx playwright install chromium`.
Real speech cannot be automated: follow [`tests/manual/REAL_MICROPHONE_TESTING.md`](tests/manual/REAL_MICROPHONE_TESTING.md)
(English, Hindi, Hinglish, Telugu, Telugu-English) on a real phone/Chrome.

## Project layout
```
boltaledger/
  run.sh  .env.example  pytest.ini  README.md
  backend/app/   main.py (ASGI app, security headers, SPA) · api.py (routes) · ledger.py (balances, txns) · voice.py (interpret→confirm)
                 nlp/ (rule parser, numbers in EN/HI/TE, Gemini adapter, reply templates) · reports.py · reminders.py · demo.py (public sandbox)
                 db.py (SQLite, BEGIN IMMEDIATE transactions) · security.py (scrypt, JWT) · money.py (integer paise) · config.py · seed.py
  backend/data/  SQLite database (git-ignored)
  frontend/src/  pages/ (Landing, Auth, Onboarding, Overview, VoicePage, Customers, Transactions, Payments, Reports, Settings)
                 ui/ (VoicePanel, SVG charts, primitives) · lib/ (api, auth, speech, router) · app/ (Shell, forms) · *.css
  tests/         backend/ (pytest) · api/ · browser/ (Playwright) · manual/ · run_all.sh
  docs/
```

## Reply language and spoken audio
| Mode | Text shown | Spoken | Speech recognizer |
|---|---|---|---|
| English | Indian English | `en-IN` | `en-IN` |
| తెలుగు | **Telugu script** (every prompt, question, balance, error, "Done!") | Telugu, `te-IN` | `te-IN` |
| हिन्दी | **Devanagari Hindi** | Hindi, `hi-IN` | `hi-IN` |
| Tanglish | romanized Telugu+English | the same sentence in Telugu script, `te-IN` | `en-IN` |
| Hinglish | romanized Hindi+English | the same sentence in Devanagari, `hi-IN` | `en-IN` |

Replies come from fixed, reviewed templates (`backend/app/nlp/messages.py`), not free LLM text, so the language and every amount are guaranteed
and a model can never alter a figure. Customer names are shown as stored and spoken in the target script (`nlp/translit.py`, best effort).

**Spoken-audio order** (`frontend/src/lib/speech.ts`): (1) a matching `te-IN`/`hi-IN` voice from `speechSynthesis.getVoices()` (it waits for `voiceschanged`);
(2) if the device has none, an MP3 from `POST /api/voice/tts` (server uses `edge-tts` neural voices `te-IN-ShrutiNeural`/`MohanNeural`, `hi-IN-SwaraNeural`/`MadhurNeural`,
falling back to `gTTS`; no key, but the **server needs internet**); (3) if neither exists Telugu/Hindi is **never read by an English voice**: the reply stays as text and the
status line says so. The Voice screen shows the active engine, e.g. `Telugu voice (te-IN)` or `Telugu server voice (te-IN)`. `BOLTA_TTS=off|edge|gtts` controls it.

## Needs API keys (everything else works without)
| Feature | Without key | With key |
|---|---|---|
| Understanding speech/text | Built-in rule parser: credit/payment/balance/history/today/summary/add-customer phrasings in 5 language modes (incl. colloquial Telugu such as *దగ్గర … తీసుకో*, *బాకీ రాయి*, *ఎవరెవరికి పైసలు ఇవ్వాలి*) | `GEMINI_API_KEY` → free-form requests, slang and partial sentences; output is still validated against the rule parser (amounts can't be invented) |
| Speech-to-text | Browser SpeechRecognition (Chrome/Edge), or type | `OPENAI_API_KEY` → Whisper via `/api/voice/transcribe` (Settings → Voice) |
| Telugu/Hindi spoken replies on devices without that voice | Text only (never an English voice) | none needed: install `edge-tts`/`gTTS` (in `requirements.txt`) and give the server internet |

## How voice stays safe
`/api/voice/interpret` never writes money. It stores a single-use, 15-minute *pending action*; only `/api/voice/confirm`
(the Confirm button) saves it, with an idempotency key so a double tap can't double-book. Missing/ambiguous name or amount → a follow-up
question. Optional "confirm by saying yes" is off by default.

## Honest notes / deviations
- **Stack:** built offline with no package installs, so: backend is **Starlette + stdlib sqlite3** (not FastAPI + SQLAlchemy); frontend is
  **React 19 + TypeScript bundled with esbuild**, hand-written CSS, hand-built SVG charts and CSS animation (not Vite/Tailwind/Recharts/Framer Motion).
  Lucide icons come from `react-icons/lu`. `package.json` lists `@types/react`; until installed, `src/shims.d.ts` supplies minimal typings.
- **Auth** is real server-side: scrypt password hashes, HMAC-signed JWT, server-side logout revocation, login throttling, per-user data scoping.
  The token is kept in `localStorage` (simple, but XSS-exposed); for production consider httpOnly cookies. Set `BOLTA_JWT_SECRET`, serve over HTTPS.
- Speech recognition accuracy (esp. Telugu/mixed speech) depends on the browser and device. Automated tests use a scripted recognizer and a fake mic stream; **real-microphone quality has not been verified**: use the manual guide.
- Spoken replies: device voice if installed, else server MP3 (needs `edge-tts`/`gTTS` **and server internet**; untested here because the sandbox had no outbound network, so only the plumbing is verified with mocks), else text only.
- Customer names in Telugu/Hindi speech are transliterated by simple rules and are approximate; the shown text keeps the stored spelling.
- Free-form requests beyond the supported phrasings need `GEMINI_API_KEY`.
- Gemini and Whisper paths are implemented but **untested here** (no keys/network). The Google Fonts link needs internet; fallbacks are set.
- Reminders are copy / "open WhatsApp with text prefilled" only; nothing is sent automatically. Single currency (INR). SQLite only.
