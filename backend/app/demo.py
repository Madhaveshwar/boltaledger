"""Public, stateless sandbox for the landing-page demo.

It runs the *real* parser, planner and ledger maths against a throw-away in-memory database that is
rebuilt on every request from sample data plus the visitor's own session log. Nothing is persisted
and no AI-provider key is ever used here.
"""
from __future__ import annotations

import sqlite3
from datetime import timezone, timedelta
from typing import Any

from . import ledger, voice
from .db import SCHEMA
from .errors import bad_request
from .nlp.llm import Providers
from .nlp.messages import msg
from .timeutil import iso, utcnow

IST = timezone(timedelta(minutes=330))
SAMPLE = [
    ("Ramesh Kumar", [("credit", 120000), ("credit", 45000), ("payment", 50000)]),
    ("Sita Devi", [("credit", 30000), ("payment", 30000), ("credit", 18000)]),
    ("Venkat Rao", [("credit", 250000), ("payment", 100000)]),
    ("Anita Sharma", [("credit", 60000)]),
]


def _session(log: list[dict]) -> tuple[sqlite3.Connection, int]:
    if len(log) > 40:
        raise bad_request("This demo session is full. Reload the page to start again.")
    conn = sqlite3.connect(":memory:", isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    stamp = iso(utcnow())
    uid = conn.execute("INSERT INTO users (email,password_hash,created_at) VALUES ('demo@sandbox','x',?)", (stamp,)).lastrowid
    now = utcnow()
    for name, entries in SAMPLE:
        c = ledger.create_customer(conn, uid, name, is_demo=True)
        for kind, paise in entries:
            ledger.create_transaction(conn, uid, customer_id=c["id"], type_=kind, amount_paise=paise, tz=IST, allow_duplicate=True, is_demo=True, now=now)
    for step in log:
        _apply(conn, uid, step)
    return conn, uid


def _apply(conn, uid: int, step: dict) -> dict:
    kind = step.get("type")
    paise = step.get("amount_paise")
    if kind not in ("credit", "payment") or not isinstance(paise, int) or not (0 < paise <= 100_000_000):
        raise bad_request("Invalid demo entry.")
    name = ledger.clean_name(step.get("customer_name"))
    row = ledger.find_customer_by_name(conn, uid, name)
    cid = row["id"] if row else ledger.create_customer(conn, uid, name, is_demo=True)["id"]
    txn, _ = ledger.create_transaction(conn, uid, customer_id=cid, type_=kind, amount_paise=paise, tz=IST, allow_duplicate=True, is_demo=True)
    return txn


def snapshot(conn, uid: int) -> list[dict]:
    return [
        {"id": c["id"], "name": c["name"], "balance_paise": c["balance_paise"], "status": c["status"]}
        for c in ledger.list_customers(conn, uid)
    ]


class _SandboxDB:
    """Adapter so voice.interpret can use the single in-memory connection."""

    def __init__(self, conn):
        self.conn = conn

    from contextlib import contextmanager

    @contextmanager
    def read(self):
        yield self.conn

    @contextmanager
    def tx(self):
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            yield self.conn
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise
        else:
            self.conn.execute("COMMIT")


def demo_interpret(text: str, language: str, log: list[dict], context: dict | None) -> dict[str, Any]:
    conn, uid = _session(log)
    try:
        providers = Providers(_NoKeys)
        out = voice.interpret(_SandboxDB(conn), uid, text, language, context, providers, IST, voice_confirm=False)
        out["customers"] = snapshot(conn, uid)
        return out
    finally:
        conn.close()


def demo_confirm(summary: dict, language: str, log: list[dict]) -> dict[str, Any]:
    conn, uid = _session(log)
    try:
        step = {"customer_name": summary.get("customer_name"), "type": summary.get("type"), "amount_paise": summary.get("amount_paise")}
        txn = _apply(conn, uid, step)
        done = voice._done_reply(conn, uid, txn, language if language in ("en", "hi", "te", "hinglish", "tanglish") else "en", utcnow())
        return {"status": "done", "reply": done["reply"], "customers": snapshot(conn, uid), "applied": step}
    finally:
        conn.close()


class _NoKeys:
    """Settings stand-in with no provider keys (the public sandbox never calls paid APIs)."""
    gemini_api_key = None
    openai_api_key = None
    gemini_model = ""
    whisper_model = ""
