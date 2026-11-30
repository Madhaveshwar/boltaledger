"""HTTP API (Starlette). Every private route requires a signed bearer token and every query is
scoped by user_id, so one shop can never read or change another shop's ledger."""
from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Callable

import jwt
from pydantic import BaseModel, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from . import demo, ledger, reports, seed, tts, voice
from .config import Settings
from .db import Database
from .errors import ApiError, bad_request, conflict, not_found
from .money import to_paise
from .nlp.llm import LLMError, Providers
from .reminders import build_reminder
from .schemas import (
    CancelIn, ConfirmIn, TtsIn, CustomerIn, CustomerPatch, DeleteAccountIn, DemoConfirmIn, DemoInterpretIn, InterpretIn,
    LoginIn, OnboardingIn, PasswordChangeIn, ProfileIn, ReminderIn, ReverseIn, SignupIn, TxnIn, TxnPatch,
)
from .security import LoginThrottle, create_token, decode_token, hash_password, verify_password
from .timeutil import iso, local_today, parse_date, parse_iso, range_bounds, to_local, utcnow

DEMO_EMAIL = "demo@boltaledger.app"
DEMO_PASSWORD = "Demo@1234"
_DUMMY_HASH = hash_password("not-a-real-password-1")


@dataclass
class AppContext:
    db: Database
    settings: Settings
    providers: Providers
    throttle: LoginThrottle
    public_hits: dict[str, list[float]]


@dataclass
class Ctx:
    request: Request
    app: AppContext
    user_id: int | None = None
    jti: str | None = None

    @property
    def tz(self):
        return self.app.settings.tz

    def q(self, name: str, default: str | None = None) -> str | None:
        return self.request.query_params.get(name, default)

    def q_int(self, name: str, default: int | None = None) -> int | None:
        raw = self.request.query_params.get(name)
        if raw in (None, ""):
            return default
        try:
            return int(raw)
        except ValueError:
            raise bad_request(f"{name} must be a number.", fields={name: "Must be a number."})


# ───────────────────────── plumbing ─────────────────────────


def _friendly(err: ValidationError) -> ApiError:
    fields: dict[str, str] = {}
    for e in err.errors():
        loc = ".".join(str(p) for p in e["loc"]) or "body"
        msg = str(e["msg"]).replace("Value error, ", "")
        if e["type"] == "missing":
            msg = "This field is required."
        elif e["type"] in ("string_too_long", "string_too_short"):
            msg = "This is too long." if e["type"] == "string_too_long" else "This is required."
        elif e["type"].endswith("_type") or e["type"].endswith("_parsing"):
            msg = "Enter a valid value."
        elif e["type"] == "literal_error":
            msg = "Choose one of the allowed options."
        fields.setdefault(loc, msg)
    first = next(iter(fields.values()), "Check the form and try again.")
    return ApiError(422, "validation_error", first, fields)


def endpoint(model: type[BaseModel] | None = None, auth: bool = True, status: int = 200):
    def deco(fn: Callable[[Ctx, Any], Any]):
        async def view(request: Request) -> Response:
            app: AppContext = request.app.state.ctx
            ctx = Ctx(request, app)
            try:
                data = None
                if model is not None:
                    try:
                        raw = await request.body()
                        payload = json.loads(raw) if raw else {}
                        if not isinstance(payload, dict):
                            raise ValueError
                    except ValueError:
                        raise bad_request("The request body must be valid JSON.")
                    try:
                        data = model.model_validate(payload)
                    except ValidationError as e:
                        raise _friendly(e)

                def run():
                    if auth:
                        _authenticate(ctx)
                    return fn(ctx, data)

                result = await run_in_threadpool(run)
                if isinstance(result, Response):
                    return result
                if isinstance(result, tuple):
                    return JSONResponse(result[0], status_code=result[1])
                return JSONResponse(result, status_code=status)
            except ApiError as e:
                return JSONResponse(e.to_json(), status_code=e.status)

        view.__name__ = fn.__name__
        return view

    return deco


def _authenticate(ctx: Ctx) -> None:
    header = ctx.request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        raise ApiError(401, "unauthenticated", "Please sign in to continue.")
    token = header[7:].strip()
    try:
        claims = decode_token(token, ctx.app.settings.jwt_secret)
    except jwt.ExpiredSignatureError:
        raise ApiError(401, "session_expired", "Your session expired. Please sign in again.")
    except jwt.PyJWTError:
        raise ApiError(401, "unauthenticated", "Please sign in to continue.")
    with ctx.app.db.read() as conn:
        if conn.execute("SELECT 1 FROM revoked_tokens WHERE jti=?", (claims["jti"],)).fetchone():
            raise ApiError(401, "unauthenticated", "You've been signed out. Please sign in again.")
        if not conn.execute("SELECT 1 FROM users WHERE id=?", (int(claims["sub"]),)).fetchone():
            raise ApiError(401, "unauthenticated", "Please sign in to continue.")
    ctx.user_id, ctx.jti = int(claims["sub"]), claims["jti"]


def _client_ip(request: Request) -> str:
    return (request.client.host if request.client else "unknown")


def _rate_limit_public(ctx: Ctx, limit: int = 40, window: int = 60) -> None:
    ip, now = _client_ip(ctx.request), time.time()
    hits = [t for t in ctx.app.public_hits.get(ip, []) if now - t < window]
    if len(hits) >= limit:
        raise ApiError(429, "rate_limited", "Too many requests. Please wait a minute and try again.")
    hits.append(now)
    ctx.app.public_hits[ip] = hits
    if len(ctx.app.public_hits) > 5000:
        ctx.app.public_hits.clear()


def _profile(conn: sqlite3.Connection, user_id: int) -> dict:
    r = conn.execute("SELECT * FROM profiles WHERE user_id=?", (user_id,)).fetchone()
    u = conn.execute("SELECT email, is_demo_account FROM users WHERE id=?", (user_id,)).fetchone()
    return {
        "email": u["email"],
        "is_demo_account": bool(u["is_demo_account"]),
        "shop_name": r["shop_name"],
        "owner_name": r["owner_name"],
        "business_type": r["business_type"],
        "language": r["language"],
        "currency": r["currency"],
        "phone": r["phone"],
        "onboarded": bool(r["onboarded"]),
        "voice_replies": bool(r["voice_replies"]),
        "voice_rate": r["voice_rate"],
        "transcription": r["transcription"],
    }


def _session(ctx: Ctx, user_id: int) -> dict:
    token, _, exp = create_token(user_id, ctx.app.settings.jwt_secret, ctx.app.settings.token_ttl_hours)
    with ctx.app.db.read() as conn:
        return {"token": token, "expires_at": iso(exp), "profile": _profile(conn, user_id)}


def _clean_phone_or_none(v: str | None) -> str | None:
    return ledger.clean_phone(v)


# ───────────────────────── auth ─────────────────────────


@endpoint(SignupIn, auth=False, status=201)
def signup(ctx: Ctx, d: SignupIn):
    stamp = iso(utcnow())
    with ctx.app.db.tx() as conn:
        if conn.execute("SELECT 1 FROM users WHERE email=?", (d.email,)).fetchone():
            raise conflict("email_taken", "An account with this email already exists. Try signing in instead.")
        uid = conn.execute("INSERT INTO users (email,password_hash,created_at) VALUES (?,?,?)", (d.email, hash_password(d.password), stamp)).lastrowid
        conn.execute("INSERT INTO profiles (user_id, updated_at) VALUES (?,?)", (uid, stamp))
    return _session(ctx, uid)


@endpoint(LoginIn, auth=False)
def login(ctx: Ctx, d: LoginIn):
    email = d.email.strip().lower()
    key = f"{_client_ip(ctx.request)}|{email}"
    if ctx.app.throttle.blocked(key):
        raise ApiError(429, "too_many_attempts", "Too many sign-in attempts. Please wait a few minutes and try again.")
    with ctx.app.db.read() as conn:
        row = conn.execute("SELECT id, password_hash FROM users WHERE email=?", (email,)).fetchone()
    ok = verify_password(d.password, row["password_hash"] if row else _DUMMY_HASH)
    if not row or not ok:
        ctx.app.throttle.record_failure(key)
        raise ApiError(401, "bad_credentials", "Email or password is incorrect.")
    ctx.app.throttle.reset(key)
    return _session(ctx, row["id"])


@endpoint(None, auth=False)
def demo_login(ctx: Ctx, _: Any):
    if not ctx.app.settings.demo_mode:
        raise ApiError(403, "demo_disabled", "Demo mode is turned off on this server.")
    stamp = iso(utcnow())
    with ctx.app.db.tx() as conn:
        row = conn.execute("SELECT id FROM users WHERE email=?", (DEMO_EMAIL,)).fetchone()
        if row:
            uid = row["id"]
        else:
            uid = conn.execute(
                "INSERT INTO users (email,password_hash,is_demo_account,created_at) VALUES (?,?,1,?)", (DEMO_EMAIL, hash_password(DEMO_PASSWORD), stamp)
            ).lastrowid
            conn.execute(
                "INSERT INTO profiles (user_id,shop_name,owner_name,business_type,language,phone,onboarded,updated_at) VALUES (?,?,?,?,?,?,1,?)",
                (uid, "Sri Lakshmi Kirana Store", "Lakshmi Devi", "kirana", "en", "9848012345", stamp),
            )
            seed.seed_demo(conn, uid, ctx.tz)
    return _session(ctx, uid)


@endpoint(None)
def logout(ctx: Ctx, _: Any):
    with ctx.app.db.tx() as conn:
        # keep the revocation list from growing forever
        conn.execute("DELETE FROM revoked_tokens WHERE expires_at < ?", (iso(utcnow()),))
        conn.execute(
            "INSERT OR IGNORE INTO revoked_tokens (jti, expires_at) VALUES (?,?)",
            (ctx.jti, iso(utcnow() + timedelta(hours=ctx.app.settings.token_ttl_hours + 1))),
        )
    return {"ok": True}


@endpoint(None)
def me(ctx: Ctx, _: Any):
    with ctx.app.db.read() as conn:
        return {"profile": _profile(conn, ctx.user_id)}


@endpoint(PasswordChangeIn)
def change_password(ctx: Ctx, d: PasswordChangeIn):
    with ctx.app.db.tx() as conn:
        row = conn.execute("SELECT password_hash, is_demo_account FROM users WHERE id=?", (ctx.user_id,)).fetchone()
        if row["is_demo_account"]:
            raise ApiError(403, "demo_account", "The shared demo account's password can't be changed.")
        if not verify_password(d.current_password, row["password_hash"]):
            raise ApiError(400, "bad_credentials", "Your current password is incorrect.", {"current_password": "Incorrect password."})
        conn.execute("UPDATE users SET password_hash=? WHERE id=?", (hash_password(d.new_password), ctx.user_id))
    return {"ok": True}


@endpoint(DeleteAccountIn)
def delete_account(ctx: Ctx, d: DeleteAccountIn):
    with ctx.app.db.tx() as conn:
        row = conn.execute("SELECT password_hash, is_demo_account FROM users WHERE id=?", (ctx.user_id,)).fetchone()
        if row["is_demo_account"]:
            raise ApiError(403, "demo_account", "The shared demo account can't be deleted.")
        if not verify_password(d.password, row["password_hash"]):
            raise ApiError(400, "bad_credentials", "Password is incorrect.", {"password": "Incorrect password."})
        conn.execute("DELETE FROM users WHERE id=?", (ctx.user_id,))
    return {"ok": True}


# ───────────────────────── profile ─────────────────────────


@endpoint(None)
def get_profile(ctx: Ctx, _: Any):
    with ctx.app.db.read() as conn:
        return _profile(conn, ctx.user_id)


@endpoint(ProfileIn)
def update_profile(ctx: Ctx, d: ProfileIn):
    changes = {k: getattr(d, k) for k in d.model_fields_set if getattr(d, k) is not None or k == "phone"}
    if "phone" in changes:
        changes["phone"] = _clean_phone_or_none(changes["phone"])
    for k in ("shop_name", "owner_name"):
        if k in changes and not changes[k]:
            raise bad_request("This can't be empty.", fields={k: "This can't be empty."})
    for k in ("voice_replies",):
        if k in changes:
            changes[k] = int(changes[k])
    if changes:
        sets = ", ".join(f"{k}=?" for k in changes)
        with ctx.app.db.tx() as conn:
            conn.execute(f"UPDATE profiles SET {sets}, updated_at=? WHERE user_id=?", [*changes.values(), iso(utcnow()), ctx.user_id])
    with ctx.app.db.read() as conn:
        return _profile(conn, ctx.user_id)


@endpoint(OnboardingIn)
def onboarding(ctx: Ctx, d: OnboardingIn):
    phone = _clean_phone_or_none(d.phone)
    with ctx.app.db.tx() as conn:
        conn.execute(
            "UPDATE profiles SET shop_name=?, owner_name=?, business_type=?, language=?, currency=?, phone=?, onboarded=1, updated_at=? WHERE user_id=?",
            (d.shop_name, d.owner_name, d.business_type, d.language, d.currency, phone, iso(utcnow()), ctx.user_id),
        )
        if d.load_sample_data:
            seed.seed_demo(conn, ctx.user_id, ctx.tz)
    with ctx.app.db.read() as conn:
        return _profile(conn, ctx.user_id)


@endpoint(None, status=201)
def load_sample_data(ctx: Ctx, _: Any):
    with ctx.app.db.tx() as conn:
        return seed.seed_demo(conn, ctx.user_id, ctx.tz)


@endpoint(None)
def clear_sample_data(ctx: Ctx, _: Any):
    with ctx.app.db.tx() as conn:
        return seed.clear_demo(conn, ctx.user_id)


@endpoint(None, auth=False)
def capabilities(ctx: Ctx, _: Any):
    p, s = ctx.app.providers, ctx.app.settings
    return {
        "ai_provider": p.llm_name,
        "ai_label": "Gemini" if p.llm_name == "gemini" else "Built-in rules (demo mode)",
        "cloud_transcription": p.whisper_available,
        "demo_mode": s.demo_mode,
        "demo_login": {"email": DEMO_EMAIL, "password": DEMO_PASSWORD} if s.demo_mode else None,
        "languages": ["en", "hi", "te"],
        "tts": tts.status(),
    }


# ───────────────────────── customers ─────────────────────────


@endpoint(None)
def list_customers(ctx: Ctx, _: Any):
    with ctx.app.db.read() as conn:
        return {"items": ledger.list_customers(conn, ctx.user_id, ctx.q("q"))}


@endpoint(CustomerIn, status=201)
def create_customer(ctx: Ctx, d: CustomerIn):
    with ctx.app.db.tx() as conn:
        return ledger.create_customer(conn, ctx.user_id, d.name, d.phone, d.notes)


def _cid(ctx: Ctx) -> int:
    try:
        return int(ctx.request.path_params["id"])
    except (KeyError, ValueError):
        raise not_found("Record")


@endpoint(None)
def get_customer(ctx: Ctx, _: Any):
    cid = _cid(ctx)
    with ctx.app.db.read() as conn:
        cust = ledger.get_customer(conn, ctx.user_id, cid)
        recent = ledger.list_transactions(conn, ctx.user_id, customer_id=cid, limit=20)
    return {"customer": cust, "transactions": recent}


@endpoint(CustomerPatch)
def update_customer(ctx: Ctx, d: CustomerPatch):
    data = {k: getattr(d, k) for k in d.model_fields_set}
    with ctx.app.db.tx() as conn:
        return ledger.update_customer(conn, ctx.user_id, _cid(ctx), data)


@endpoint(None)
def delete_customer(ctx: Ctx, _: Any):
    confirmed = ctx.q("confirm") in ("1", "true", "yes")
    with ctx.app.db.tx() as conn:
        ledger.delete_customer(conn, ctx.user_id, _cid(ctx), confirmed)
    return {"ok": True}


# ───────────────────────── transactions ─────────────────────────


@endpoint(TxnIn, status=201)
def create_transaction(ctx: Ctx, d: TxnIn):
    paise = to_paise(d.amount, allow_negative=d.type == "adjustment")
    with ctx.app.db.tx() as conn:
        txn, replayed = ledger.create_transaction(
            conn, ctx.user_id, customer_id=d.customer_id, type_=d.type, amount_paise=paise, description=d.description or "",
            occurred_at=d.occurred_at, tz=ctx.tz, source="manual", idempotency_key=d.idempotency_key, allow_duplicate=d.allow_duplicate,
        )
        customer = ledger.get_customer(conn, ctx.user_id, d.customer_id)
    return ({"transaction": txn, "customer": customer, "replayed": replayed}, 200 if replayed else 201)


@endpoint(None)
def list_transactions(ctx: Ctx, _: Any):
    d_from, d_to = parse_date(ctx.q("from"), "from"), parse_date(ctx.q("to"), "to")
    start, end = range_bounds(d_from, d_to, ctx.tz)
    with ctx.app.db.read() as conn:
        return ledger.list_transactions(
            conn, ctx.user_id, q=ctx.q("q"), type_=ctx.q("type") or None, status=ctx.q("status") or None,
            customer_id=ctx.q_int("customer_id"), start=start, end=end, limit=ctx.q_int("limit", 50) or 50, offset=ctx.q_int("offset", 0) or 0,
        )


@endpoint(None)
def get_transaction(ctx: Ctx, _: Any):
    with ctx.app.db.read() as conn:
        return ledger.get_transaction(conn, ctx.user_id, _cid(ctx))


@endpoint(TxnPatch)
def update_transaction(ctx: Ctx, d: TxnPatch):
    changes: dict[str, Any] = {}
    for k in d.model_fields_set:
        v = getattr(d, k)
        if k == "amount":
            if v is None:
                continue
            with ctx.app.db.read() as conn:
                current = ledger.get_transaction(conn, ctx.user_id, _cid(ctx))
            changes["amount_paise"] = to_paise(v, allow_negative=current["type"] == "adjustment")
        elif v is not None:
            changes[k] = v
    with ctx.app.db.tx() as conn:
        txn = ledger.update_transaction(conn, ctx.user_id, _cid(ctx), changes, ctx.tz)
        customer = ledger.get_customer(conn, ctx.user_id, txn["customer_id"])
    return {"transaction": txn, "customer": customer}


@endpoint(ReverseIn)
def reverse_transaction(ctx: Ctx, d: ReverseIn):
    with ctx.app.db.tx() as conn:
        txn = ledger.reverse_transaction(conn, ctx.user_id, _cid(ctx), d.reason or "")
        customer = ledger.get_customer(conn, ctx.user_id, txn["customer_id"])
    return {"transaction": txn, "customer": customer}


# ───────────────────────── dashboard, payments, reports ─────────────────────────


@endpoint(None)
def dashboard(ctx: Ctx, _: Any):
    with ctx.app.db.read() as conn:
        return reports.overview(conn, ctx.user_id, ctx.tz)


@endpoint(None)
def payments(ctx: Ctx, _: Any):
    with ctx.app.db.read() as conn:
        return reports.payments_overview(conn, ctx.user_id)


@endpoint(ReminderIn)
def reminder(ctx: Ctx, d: ReminderIn):
    with ctx.app.db.read() as conn:
        cust = ledger.get_customer(conn, ctx.user_id, d.customer_id)
        prof = _profile(conn, ctx.user_id)
    if cust["balance_paise"] <= 0:
        raise conflict("nothing_pending", f"{cust['name']} has nothing pending, so there's no reminder to send.")
    last = to_local(cust["last_txn_at"], ctx.tz).strftime("%d %b") if cust["last_txn_at"] else None
    return build_reminder(
        name=cust["name"], shop=prof["shop_name"], balance_paise=cust["balance_paise"], last_date=last,
        language=d.language, script=d.script, tone=d.tone, phone=cust["phone"],
    )


def _range(ctx: Ctx):
    today = local_today(ctx.tz)
    d_to = parse_date(ctx.q("to"), "to") or today
    d_from = parse_date(ctx.q("from"), "from") or (d_to - timedelta(days=29))
    return d_from, d_to


@endpoint(None)
def report_summary(ctx: Ctx, _: Any):
    d_from, d_to = _range(ctx)
    with ctx.app.db.read() as conn:
        return reports.summary_report(conn, ctx.user_id, d_from, d_to, ctx.tz)


@endpoint(None)
def report_export(ctx: Ctx, _: Any):
    kind = ctx.q("kind", "transactions")
    d_from, d_to = parse_date(ctx.q("from"), "from"), parse_date(ctx.q("to"), "to")
    if kind == "daily":
        d_from, d_to = _range(ctx)
    with ctx.app.db.read() as conn:
        body = reports.export_csv(conn, ctx.user_id, kind or "", d_from, d_to, ctx.tz)
    fname = f"boltaledger-{kind}-{local_today(ctx.tz).isoformat()}.csv"
    return Response(body, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{fname}"'})


@endpoint(None)
def export_everything(ctx: Ctx, _: Any):
    with ctx.app.db.read() as conn:
        data = reports.export_all(conn, ctx.user_id)
    fname = f"boltaledger-backup-{local_today(ctx.tz).isoformat()}.json"
    return Response(json.dumps(data, ensure_ascii=False, indent=2), media_type="application/json", headers={"Content-Disposition": f'attachment; filename="{fname}"'})


# ───────────────────────── voice ─────────────────────────


@endpoint(InterpretIn)
def voice_interpret(ctx: Ctx, d: InterpretIn):
    return voice.interpret(ctx.app.db, ctx.user_id, d.text, d.language, d.context, ctx.app.providers, ctx.tz, d.voice_confirm)


@endpoint(ConfirmIn)
def voice_confirm(ctx: Ctx, d: ConfirmIn):
    with ctx.app.db.tx() as conn:
        return voice.confirm_pending(conn, ctx.user_id, d.pending_id, ctx.tz, d.allow_duplicate)


@endpoint(CancelIn)
def voice_cancel(ctx: Ctx, d: CancelIn):
    with ctx.app.db.tx() as conn:
        return voice.cancel_pending(conn, ctx.user_id, d.pending_id)


async def voice_transcribe(request: Request) -> Response:
    app: AppContext = request.app.state.ctx
    ctx = Ctx(request, app)
    try:
        await run_in_threadpool(_authenticate, ctx)
        if not app.providers.whisper_available:
            raise ApiError(501, "transcription_unavailable", "Cloud transcription isn't set up on this server. Use the browser microphone or type instead.")
        form = await request.form()
        audio = form.get("audio")
        if audio is None or not hasattr(audio, "read"):
            raise bad_request("Attach an audio recording.")
        data = await audio.read()
        if not data or len(data) > 10 * 1024 * 1024:
            raise bad_request("The recording is empty or too large (limit 10 MB).")
        language = str(form.get("language") or "")

        def run():
            try:
                return {"text": app.providers.transcribe(data, getattr(audio, "filename", "speech.webm"), getattr(audio, "content_type", "audio/webm"), language)}
            except LLMError as e:
                raise ApiError(502, "transcription_failed", "The transcription service didn't respond. Please try again or type instead.") from e

        return JSONResponse(await run_in_threadpool(run))
    except ApiError as e:
        return JSONResponse(e.to_json(), status_code=e.status)


@endpoint(TtsIn)
def voice_tts(ctx: Ctx, d: TtsIn):
    """MP3 speech for Telugu/Hindi/Indian English when the device has no matching voice installed."""
    if not tts.engines():
        raise ApiError(501, "tts_unavailable", "Server speech isn't installed here. Install edge-tts or gTTS, or use a device voice.")
    try:
        audio, engine = tts.synthesize(ctx.user_id, d.text, d.lang, d.rate)
    except tts.TTSError as e:
        raise ApiError(502, "tts_failed", "Couldn't generate speech right now. The reply is still shown as text.") from e
    return Response(audio, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=600", "X-TTS-Engine": engine})


# ───────────────────────── public sandbox ─────────────────────────


@endpoint(DemoInterpretIn, auth=False)
def public_demo_interpret(ctx: Ctx, d: DemoInterpretIn):
    _rate_limit_public(ctx)
    return demo.demo_interpret(d.text, d.language, d.log, d.context)


@endpoint(DemoConfirmIn, auth=False)
def public_demo_confirm(ctx: Ctx, d: DemoConfirmIn):
    _rate_limit_public(ctx)
    return demo.demo_confirm(d.summary, d.language, d.log)


@endpoint(None, auth=False)
def public_demo_customers(ctx: Ctx, _: Any):
    _rate_limit_public(ctx)
    conn, uid = demo._session([])
    try:
        return {"customers": demo.snapshot(conn, uid)}
    finally:
        conn.close()


@endpoint(None, auth=False)
def health(ctx: Ctx, _: Any):
    with ctx.app.db.read() as conn:
        conn.execute("SELECT 1").fetchone()
    return {"status": "ok"}


ROUTES = [
    Route("/api/health", health),
    Route("/api/capabilities", capabilities),
    Route("/api/auth/signup", signup, methods=["POST"]),
    Route("/api/auth/login", login, methods=["POST"]),
    Route("/api/auth/demo", demo_login, methods=["POST"]),
    Route("/api/auth/logout", logout, methods=["POST"]),
    Route("/api/auth/me", me),
    Route("/api/auth/password", change_password, methods=["POST"]),
    Route("/api/auth/account", delete_account, methods=["DELETE"]),
    Route("/api/profile", get_profile, methods=["GET"]),
    Route("/api/profile", update_profile, methods=["PUT"]),
    Route("/api/profile/onboarding", onboarding, methods=["POST"]),
    Route("/api/sample-data", load_sample_data, methods=["POST"]),
    Route("/api/sample-data", clear_sample_data, methods=["DELETE"]),
    Route("/api/customers", list_customers, methods=["GET"]),
    Route("/api/customers", create_customer, methods=["POST"]),
    Route("/api/customers/{id}", get_customer, methods=["GET"]),
    Route("/api/customers/{id}", update_customer, methods=["PATCH"]),
    Route("/api/customers/{id}", delete_customer, methods=["DELETE"]),
    Route("/api/transactions", list_transactions, methods=["GET"]),
    Route("/api/transactions", create_transaction, methods=["POST"]),
    Route("/api/transactions/{id}", get_transaction, methods=["GET"]),
    Route("/api/transactions/{id}", update_transaction, methods=["PATCH"]),
    Route("/api/transactions/{id}/reverse", reverse_transaction, methods=["POST"]),
    Route("/api/dashboard/overview", dashboard),
    Route("/api/payments/overview", payments),
    Route("/api/payments/reminder", reminder, methods=["POST"]),
    Route("/api/reports/summary", report_summary),
    Route("/api/reports/export", report_export),
    Route("/api/export/all", export_everything),
    Route("/api/voice/interpret", voice_interpret, methods=["POST"]),
    Route("/api/voice/confirm", voice_confirm, methods=["POST"]),
    Route("/api/voice/cancel", voice_cancel, methods=["POST"]),
    Route("/api/voice/transcribe", voice_transcribe, methods=["POST"]),
    Route("/api/voice/tts", voice_tts, methods=["POST"]),
    Route("/api/public/demo/customers", public_demo_customers),
    Route("/api/public/demo/interpret", public_demo_interpret, methods=["POST"]),
    Route("/api/public/demo/confirm", public_demo_confirm, methods=["POST"]),
]
