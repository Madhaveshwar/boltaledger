"""Voice assistant brain: understand → plan → (explicit) confirm.

Rules the whole module is built around:
  * Nothing that changes money is saved by `interpret`. It stores a *pending action* and asks.
  * A pending action is single-use, expires after 15 minutes and is saved with an idempotency key,
    so a double tap or a retried request can never book the same entry twice.
  * Missing or ambiguous facts (customer, amount, credit-vs-payment) become follow-up questions.
    Nothing is invented.
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from . import ledger, reports
from .errors import ApiError, bad_request, conflict, not_found
from .money import inr, to_paise
from .nlp.llm import LLMError, Providers, merge_llm
from .nlp.messages import msg
from .nlp.parser import Parsed, parse, parse_slot, resolve_date
from .timeutil import day_bounds, iso, local_today, parse_iso, utcnow

PENDING_TTL = timedelta(minutes=15)
TXN_INTENTS = {"add_credit", "add_payment", "transaction_unclear"}
REPORT_INTENTS = {"to_collect", "collected_today", "outstanding_report", "today_transactions", "add_customer"}


# ───────────────────────── understanding ─────────────────────────


def _draft_from_parsed(p: Parsed) -> dict[str, Any]:
    amb = p.ambiguous_customers
    res = p.customer_resolved
    return {
        "intent": p.intent,
        "type": p.txn_type,
        "amount": str(p.amount) if p.amount is not None else None,
        "amount_candidates": [str(a) for a in p.amount_candidates],
        "customer_id": res.id if res else None,
        "customer_name": res.name if res else None,
        "customer_choices": [{"id": m.id, "name": m.name} for m in amb],
        "similar": [{"id": m.id, "name": m.name} for m in p.customer_matches[:3]],
        "name_guess": p.name_guess if (p.intent == "add_customer" or not (res or amb)) else None,
        "description": p.description,
        "date_hint": p.date_hint,
        "period": p.period,
    }


def understand(
    text: str, customers: list[dict], context: dict | None, providers: Providers, language: str
) -> tuple[dict[str, Any], str, list[str]]:
    """Returns (draft, provider_used, notes)."""
    ctx = context or {}
    draft, awaiting = ctx.get("draft"), ctx.get("awaiting")
    notes: list[str] = []
    fresh = parse(text, customers)

    if draft and awaiting in {"amount", "customer", "type", "new_name"}:
        filled = _apply_slot(dict(draft), awaiting, text, customers)
        new_command = (
            fresh.intent in REPORT_INTENTS - {"add_customer"}
            or (fresh.intent in TXN_INTENTS and (fresh.amount or fresh.amount_candidates) and (fresh.customer_matches or fresh.name_guess))
        )
        if filled is not None and not new_command:
            return filled, "rules", notes

    provider = "rules"
    parsed = fresh
    if providers.llm_name == "gemini":
        try:
            data = providers.gemini_extract(text, language, [c["name"] for c in customers])
            parsed = merge_llm(text, data, customers)
            provider = "gemini"
            notes += parsed.notes
        except LLMError:
            notes.append("llm_unavailable_used_rules")
    return _draft_from_parsed(parsed), provider, notes


def _apply_slot(draft: dict, slot: str, text: str, customers: list[dict]) -> dict | None:
    if slot == "new_name":
        cleaned = " ".join(text.replace("’", "'").split()).strip(" .,!?")
        if not cleaned:
            return None
        draft["name_guess"] = cleaned if not cleaned.isascii() or not cleaned.islower() else cleaned.title()
        return draft
    choices = draft.get("customer_choices") or None
    p = parse_slot(slot, text, customers, choices=choices)
    if slot == "amount":
        if p.amount is not None:
            draft["amount"], draft["amount_candidates"] = str(p.amount), []
            return draft
        if p.amount_candidates:
            draft["amount_candidates"] = [str(a) for a in p.amount_candidates]
            return draft
        return None
    if slot == "type":
        if p.txn_type:
            draft["type"] = p.txn_type
            return draft
        return None
    if slot == "customer":
        res = p.customer_resolved
        if res:
            draft.update(customer_id=res.id, customer_name=res.name, customer_choices=[], name_guess=None)
            return draft
        if len(p.customer_matches) > 1:
            draft["customer_choices"] = [{"id": m.id, "name": m.name} for m in p.customer_matches[:5]]
            return draft
        if p.name_guess:
            draft.update(customer_id=None, customer_name=None, customer_choices=[], name_guess=p.name_guess)
            return draft
    return None


# ───────────────────────── planning ─────────────────────────


def _result(status: str, draft: dict | None, provider: str, reply: dict, **extra: Any) -> dict[str, Any]:
    out = {
        "status": status,  # confirm | needs_info | answer | unknown
        "intent": (draft or {}).get("intent", "unknown"),
        "provider": provider,
        "reply": reply,
        "pending": None,
        "awaiting": None,
        "context": None,
        "choices": [],
        "data": None,
    }
    out.update(extra)
    return out


def _ask(draft: dict, slot: str, provider: str, reply: dict, choices: list[dict] | None = None, **extra: Any) -> dict[str, Any]:
    return _result(
        "needs_info", draft, provider, reply, awaiting=slot, context={"awaiting": slot, "draft": draft}, choices=choices or [], **extra
    )


def plan(
    conn: sqlite3.Connection,
    user_id: int,
    draft: dict[str, Any],
    language: str,
    tz: timezone,
    provider: str,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or utcnow()
    intent = draft["intent"]
    if intent in TXN_INTENTS:
        return _plan_transaction(conn, user_id, draft, language, tz, provider, now)
    if intent in ("get_balance", "get_history"):
        return _plan_customer_query(conn, user_id, draft, language, provider, now)
    if intent == "add_customer":
        return _plan_add_customer(conn, user_id, draft, language, provider, now)
    if intent in ("today_transactions", "collected_today", "to_collect", "outstanding_report"):
        return _plan_report(conn, user_id, draft, language, tz, provider, now)
    return _result("unknown", draft, provider, msg("unknown", language))


def _need_customer(draft: dict, language: str, provider: str) -> dict[str, Any] | None:
    """Ask for the customer if it isn't uniquely known. Returns None when a customer is resolved."""
    if draft.get("customer_id"):
        return None
    if draft.get("customer_choices"):
        names = ", ".join(c["name"] for c in draft["customer_choices"])
        return _ask(
            draft, "customer", provider, msg("ask_which", language, names=names),
            choices=[{"label": c["name"], "reply": c["name"]} for c in draft["customer_choices"]],
        )
    if draft.get("name_guess"):
        return _ask(draft, "customer", provider, msg("ask_customer_not_found", language, name=draft["name_guess"]))
    return _ask(draft, "customer", provider, msg("ask_customer", language))


def _plan_transaction(conn, user_id, draft, language, tz, provider, now) -> dict[str, Any]:
    if draft["intent"] == "add_credit" and not draft.get("type"):
        draft["type"] = "credit"
    if draft["intent"] == "add_payment" and not draft.get("type"):
        draft["type"] = "payment"
    unknown_name = None if draft.get("customer_id") else draft.get("name_guess")

    if draft.get("customer_choices") or not (draft.get("customer_id") or unknown_name):
        return _need_customer(draft, language, provider)  # type: ignore[return-value]

    display_name = draft.get("customer_name") or unknown_name

    if draft.get("amount_candidates"):
        amounts = ", ".join(inr(to_paise(a)) for a in draft["amount_candidates"])
        return _ask(draft, "amount", provider, msg("ask_amount_many", language, amounts=amounts),
                    choices=[{"label": inr(to_paise(a)), "reply": str(a)} for a in draft["amount_candidates"]])
    if not draft.get("amount"):
        return _ask(draft, "amount", provider, msg("ask_amount", language, name=display_name))
    try:
        amount_paise = to_paise(draft["amount"])
    except ApiError as e:
        draft["amount"] = None
        return _ask(draft, "amount", provider, msg("bad_amount", language, why=e.message))

    if draft.get("type") not in ("credit", "payment"):
        return _ask(
            draft, "type", provider, msg("ask_type", language, name=display_name, amt_p=amount_paise),
            choices=[{"label": "Credit given (udhaar)", "reply": "credit"}, {"label": "Payment received", "reply": "payment"}],
        )
    type_ = draft["type"]

    if unknown_name and type_ == "payment":
        # a payment from someone who isn't a customer is almost certainly a misheard name
        return _ask(draft, "customer", provider, msg("ask_customer_not_found", language, name=unknown_name))

    occurred = resolve_date(draft.get("date_hint"), local_today(tz, now))
    try:
        from .timeutil import parse_occurred_at

        occurred_iso = parse_occurred_at(occurred, tz, now) if occurred else None
    except ApiError as e:
        return _result("answer", draft, provider, {"text": e.message, "speech": e.message, "lang": msg("unknown", language)["lang"]})

    extras: list[tuple[str, dict]] = []
    bal_before = None
    if draft.get("customer_id"):
        cust = ledger.get_customer(conn, user_id, int(draft["customer_id"]), now)
        bal_before = cust["balance_paise"]
        if type_ == "payment" and amount_paise > max(bal_before, 0):
            extras.append(("extra_over", {"name": cust["name"], "owed_p": max(bal_before, 0), "over_p": amount_paise - max(bal_before, 0)}))
    if draft.get("date_hint") in ("yesterday",):
        extras.append(("extra_yesterday", {}))
    elif occurred and draft.get("date_hint") not in (None, "today"):
        extras.append(("extra_dated", {"date": occurred}))

    payload = {
        "customer_id": draft.get("customer_id"),
        "create_customer_name": unknown_name if unknown_name else None,
        "customer_name": display_name,
        "type": type_,
        "amount_paise": amount_paise,
        "description": draft.get("description") or "",
        "occurred_at": occurred_iso,
        "language": language,
    }
    pending = _store_pending(conn, user_id, "transaction", payload, now)
    if unknown_name:
        reply = msg("confirm_credit_new", language, name=display_name, amt_p=amount_paise)
    else:
        reply = msg("confirm_credit" if type_ == "credit" else "confirm_payment", language, name=display_name, amt_p=amount_paise, extras=extras)
    summary = {
        "kind": "transaction",
        "customer_name": display_name,
        "new_customer": bool(unknown_name),
        "type": type_,
        "amount_paise": amount_paise,
        "description": payload["description"],
        "occurred_at": occurred_iso,
        "balance_before_paise": bal_before,
        "balance_after_paise": None if bal_before is None else bal_before + (amount_paise if type_ == "credit" else -amount_paise),
    }
    return _result(
        "confirm", draft, provider, reply,
        pending={"id": pending, "summary": summary},
        context={"awaiting": "confirm", "pending_id": pending},
        awaiting="confirm",
    )


def _plan_customer_query(conn, user_id, draft, language, provider, now) -> dict[str, Any]:
    need = _need_customer(draft, language, provider)
    if need:
        return need
    cust = ledger.get_customer(conn, user_id, int(draft["customer_id"]), now)
    name, bal = cust["name"], cust["balance_paise"]
    if draft["intent"] == "get_history":
        items = ledger.list_transactions(conn, user_id, customer_id=cust["id"], limit=8)["items"]
        reply = msg("history", language, name=name, n=len(items)) if items else msg("history_none", language, name=name)
        return _result("answer", draft, provider, reply, data={"type": "history", "customer": cust, "transactions": items})
    if bal > 0:
        reply = msg("balance_owes", language, name=name, bal_p=bal)
    elif bal < 0:
        reply = msg("balance_advance", language, name=name, adv_p=-bal)
    else:
        reply = msg("balance_clear", language, name=name)
    return _result("answer", draft, provider, reply, data={"type": "balance", "customer": cust})


def _plan_add_customer(conn, user_id, draft, language, provider, now) -> dict[str, Any]:
    name = (draft.get("name_guess") or "").strip()
    if not name:
        return _ask(draft, "new_name", provider, msg("ask_new_name", language))
    try:
        name = ledger.clean_name(name)
    except ApiError as e:
        return _result("answer", draft, provider, {"text": e.message, "speech": e.message, "lang": msg("unknown", language)["lang"]})
    if ledger.find_customer_by_name(conn, user_id, name):
        return _result("answer", draft, provider, msg("customer_exists", language, name=name))
    extras: list[tuple[str, dict]] = []
    similar = [s["name"] for s in (draft.get("similar") or []) if s["name"].lower() != name.lower()]
    if similar:
        extras.append(("extra_similar", {"similar": similar[0]}))
    pending = _store_pending(conn, user_id, "add_customer", {"name": name, "language": language}, now)
    return _result(
        "confirm", draft, provider, msg("confirm_add_customer", language, name=name, extras=extras),
        pending={"id": pending, "summary": {"kind": "add_customer", "customer_name": name}},
        context={"awaiting": "confirm", "pending_id": pending}, awaiting="confirm",
    )


def _plan_report(conn, user_id, draft, language, tz, provider, now) -> dict[str, Any]:
    intent = draft["intent"]
    today = local_today(tz, now)
    start, end = day_bounds(today, tz)
    if intent in ("today_transactions", "collected_today"):
        res = ledger.list_transactions(conn, user_id, start=start, end=end, limit=100, status="active")
        n = res["total"]
        credit, coll = res["totals"]["credit_paise"], res["totals"]["payments_paise"]
        data = {"type": "summary", "title": "Today", "credit_paise": credit, "collections_paise": coll, "count": n, "transactions": res["items"]}
        if intent == "today_transactions":
            reply = msg("today_tx", language, n=n, credit_p=credit, coll_p=coll) if n else msg("today_none", language)
        else:
            n_pay = sum(1 for t in res["items"] if t["type"] == "payment")
            reply = msg("collected_today", language, coll_p=coll, n=n_pay) if coll else msg("collected_none", language)
        return _result("answer", draft, provider, reply, data=data)

    customers = ledger.list_customers(conn, user_id, now=now)
    owing = sorted((c for c in customers if c["balance_paise"] > 0), key=lambda c: -c["balance_paise"])
    period_k = None
    if intent == "outstanding_report" and draft.get("period") in ("month", "week"):
        first = date(today.year, today.month, 1) if draft["period"] == "month" else today - timedelta(days=today.weekday())
        p_start = day_bounds(first, tz)[0]
        owing = [c for c in owing if c["last_txn_at"] and c["last_txn_at"] >= p_start]
        period_k = "period_month" if draft["period"] == "month" else "period_week"
    total = sum(c["balance_paise"] for c in owing)
    if intent == "to_collect":
        if not owing:
            return _result("answer", draft, provider, msg("to_collect_none", language), data={"type": "customers", "customers": [], "total_paise": 0})
        top = ", ".join(f"{c['name']} ({inr(c['balance_paise'])})" for c in owing[:3])
        return _result("answer", draft, provider, msg("to_collect", language, amt_p=total, n=len(owing), top=top),
                       data={"type": "customers", "customers": owing[:8], "total_paise": total})
    if not owing:
        return _result("answer", draft, provider, msg("outstanding_none", language, period_k=period_k), data={"type": "customers", "customers": [], "total_paise": 0})
    return _result("answer", draft, provider, msg("outstanding", language, amt_p=total, n=len(owing), period_k=period_k),
                   data={"type": "customers", "customers": owing[:10], "total_paise": total, "period": draft.get("period")})


# ───────────────────────── pending actions ─────────────────────────


def _store_pending(conn: sqlite3.Connection, user_id: int, kind: str, payload: dict, now: datetime) -> str:
    # Only one open confirmation at a time: a new request supersedes older unconfirmed ones.
    conn.execute(
        "UPDATE pending_actions SET status='cancelled', resolved_at=? WHERE user_id=? AND status='pending'",
        (iso(now), user_id),
    )
    pid = uuid.uuid4().hex
    conn.execute(
        "INSERT INTO pending_actions (id,user_id,kind,payload,status,created_at,expires_at) VALUES (?,?,?,?, 'pending', ?, ?)",
        (pid, user_id, kind, json.dumps(payload), iso(now), iso(now + PENDING_TTL)),
    )
    return pid


def confirm_pending(
    conn: sqlite3.Connection, user_id: int, pending_id: str, tz: timezone, allow_duplicate: bool = False, now: datetime | None = None
) -> dict[str, Any]:
    now = now or utcnow()
    row = conn.execute("SELECT * FROM pending_actions WHERE id=? AND user_id=?", (pending_id, user_id)).fetchone()
    if not row:
        raise not_found("Confirmation")
    payload = json.loads(row["payload"])
    language = payload.get("language", "en")

    if row["status"] == "confirmed":  # double tap / retried request → return the original result
        return _replay_confirmed(conn, user_id, row, payload, language, now)
    if row["status"] == "cancelled":
        raise conflict("cancelled", "This was cancelled. Please say it again.")
    if row["status"] == "expired" or parse_iso(row["expires_at"]) < now:
        conn.execute("UPDATE pending_actions SET status='expired', resolved_at=? WHERE id=? AND status='pending'", (iso(now), pending_id))
        raise ApiError(410, "expired", "That confirmation expired. Please say it again.")

    claimed = conn.execute(
        "UPDATE pending_actions SET status='confirmed', resolved_at=? WHERE id=? AND user_id=? AND status='pending'",
        (iso(now), pending_id, user_id),
    )
    if claimed.rowcount != 1:  # lost a race with another request
        raise conflict("already_resolved", "This was already handled.")

    if row["kind"] == "add_customer":
        cust = ledger.create_customer(conn, user_id, payload["name"])
        return {"status": "done", "reply": msg("done_add_customer", language, name=cust["name"]), "customer": cust, "transaction": None}

    if row["kind"] != "transaction":
        raise bad_request("Unknown action.")
    cid = payload.get("customer_id")
    if payload.get("create_customer_name"):
        cust = ledger.create_customer(conn, user_id, payload["create_customer_name"])
        cid = cust["id"]
    txn, _ = ledger.create_transaction(
        conn, user_id, customer_id=int(cid), type_=payload["type"], amount_paise=payload["amount_paise"],
        description=payload.get("description", ""), occurred_at=payload.get("occurred_at"), tz=tz, source="voice",
        idempotency_key=f"voice:{pending_id}", allow_duplicate=allow_duplicate, now=now,
    )
    return _done_reply(conn, user_id, txn, language, now)


def _replay_confirmed(conn, user_id, row, payload, language, now) -> dict[str, Any]:
    if row["kind"] == "add_customer":
        found = ledger.find_customer_by_name(conn, user_id, payload["name"])
        cust = ledger.get_customer(conn, user_id, found["id"], now) if found else None
        return {"status": "done", "replayed": True, "reply": msg("done_add_customer", language, name=payload["name"]), "customer": cust, "transaction": None}
    t = conn.execute(
        "SELECT t.*, c.name AS customer_name FROM transactions t JOIN customers c ON c.id=t.customer_id WHERE t.user_id=? AND t.idempotency_key=?",
        (user_id, f"voice:{row['id']}"),
    ).fetchone()
    if not t:
        raise conflict("already_resolved", "This was already handled.")
    out = _done_reply(conn, user_id, ledger._txn_row(t), language, now)
    out["replayed"] = True
    return out


def _done_reply(conn, user_id, txn, language, now) -> dict[str, Any]:
    cust = ledger.get_customer(conn, user_id, txn["customer_id"], now)
    bal = cust["balance_paise"]
    amt, name = txn["amount_paise"], cust["name"]
    if txn["type"] == "credit":
        reply = msg("done_credit", language, name=name, amt_p=amt, bal_p=bal)
    elif bal == 0:
        reply = msg("done_payment_clear", language, name=name, amt_p=amt)
    elif bal < 0:
        reply = msg("done_payment_advance", language, name=name, amt_p=amt, adv_p=-bal)
    else:
        reply = msg("done_payment", language, name=name, amt_p=amt, bal_p=bal)
    return {"status": "done", "reply": reply, "customer": cust, "transaction": txn}


def cancel_pending(conn: sqlite3.Connection, user_id: int, pending_id: str, now: datetime | None = None) -> dict[str, Any]:
    now = now or utcnow()
    row = conn.execute("SELECT * FROM pending_actions WHERE id=? AND user_id=?", (pending_id, user_id)).fetchone()
    if not row:
        raise not_found("Confirmation")
    language = json.loads(row["payload"]).get("language", "en")
    if row["status"] == "confirmed":
        raise conflict("already_resolved", "This was already saved, so it can't be cancelled. Reverse it from Transactions if needed.")
    conn.execute("UPDATE pending_actions SET status='cancelled', resolved_at=? WHERE id=? AND user_id=? AND status='pending'", (iso(now), pending_id, user_id))
    return {"status": "cancelled", "reply": msg("cancelled", language)}


# ───────────────────────── orchestration ─────────────────────────


def _short_yes_no(text: str) -> str | None:
    """'yes'/'no' only counts when the whole utterance is a short reply (≤3 words)."""
    if len(text.split()) > 3:
        return None
    p = parse_slot("yes_no", text, [])
    if "yes" in p.notes:
        return "yes"
    if "no" in p.notes:
        return "no"
    return None


def interpret(
    db,
    user_id: int,
    text: str,
    language: str,
    context: dict | None,
    providers: Providers,
    tz: timezone,
    voice_confirm: bool = False,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Interpret one utterance. Never saves a ledger entry unless the user said an explicit,
    short "yes" to a pending confirmation *and* spoken confirmation is enabled in their settings."""
    now = now or utcnow()
    language = language if language in ("en", "hi", "te", "hinglish", "tanglish") else "en"
    text = " ".join((text or "").split())
    if not text:
        raise bad_request("Say or type something first.", fields={"text": "Say or type something first."})
    if len(text) > 500:
        raise bad_request("That's too long. Try a shorter sentence.", fields={"text": "Too long."})
    ctx = context or {}

    if ctx.get("awaiting") == "confirm" and ctx.get("pending_id"):
        answer = _short_yes_no(text)
        if answer == "no":
            with db.tx() as conn:
                out = cancel_pending(conn, user_id, ctx["pending_id"], now)
            return {**_empty(out["reply"]), "status": "cancelled"}
        if answer == "yes" and voice_confirm:
            with db.tx() as conn:
                out = confirm_pending(conn, user_id, ctx["pending_id"], tz, False, now)
            return {**_empty(out["reply"]), "status": "done", "transaction": out.get("transaction"), "customer": out.get("customer")}

    with db.read() as conn:
        customers = ledger.list_customers(conn, user_id, now=now)
    draft, provider, notes = understand(text, customers, ctx or None, providers, language)  # network call outside any write lock
    with db.tx() as conn:
        result = plan(conn, user_id, draft, language, tz, provider, now)
    result["notes"] = notes
    return result


def _empty(reply: dict) -> dict[str, Any]:
    return {"status": "answer", "intent": "confirm", "provider": "rules", "reply": reply, "pending": None,
            "awaiting": None, "context": None, "choices": [], "data": None, "notes": []}
