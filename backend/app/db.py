"""SQLite persistence (standard-library sqlite3).

Every write goes through `Database.tx()`, which opens a BEGIN IMMEDIATE transaction and
commits or rolls back as a unit, so a ledger entry and its audit trail can never be half-saved.
"""
from __future__ import annotations

import contextlib
import sqlite3
from pathlib import Path
from typing import Iterator

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    is_demo_account INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS profiles (
    user_id       INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    shop_name     TEXT NOT NULL DEFAULT '',
    owner_name    TEXT NOT NULL DEFAULT '',
    business_type TEXT NOT NULL DEFAULT 'grocery',
    language      TEXT NOT NULL DEFAULT 'en',
    currency      TEXT NOT NULL DEFAULT 'INR',
    phone         TEXT,
    onboarded     INTEGER NOT NULL DEFAULT 0,
    voice_replies INTEGER NOT NULL DEFAULT 1,
    voice_rate    REAL    NOT NULL DEFAULT 1.0,
    transcription TEXT    NOT NULL DEFAULT 'browser',
    updated_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS customers (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name       TEXT NOT NULL,
    phone      TEXT,
    notes      TEXT,
    is_demo    INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_customers_user ON customers(user_id);

CREATE TABLE IF NOT EXISTS transactions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    customer_id     INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    type            TEXT NOT NULL CHECK (type IN ('credit','payment','adjustment')),
    -- credit/payment: always > 0.  adjustment: signed (+ raises what the customer owes, - lowers it).
    amount_paise    INTEGER NOT NULL CHECK (amount_paise <> 0),
    description     TEXT NOT NULL DEFAULT '',
    occurred_at     TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','reversed')),
    reversed_at     TEXT,
    reversal_reason TEXT,
    source          TEXT NOT NULL DEFAULT 'manual' CHECK (source IN ('manual','voice','demo')),
    is_demo         INTEGER NOT NULL DEFAULT 0,
    idempotency_key TEXT,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    CHECK (type = 'adjustment' OR amount_paise > 0)
);
CREATE INDEX IF NOT EXISTS idx_txn_user_time ON transactions(user_id, occurred_at);
CREATE INDEX IF NOT EXISTS idx_txn_customer ON transactions(customer_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_txn_idem ON transactions(user_id, idempotency_key)
    WHERE idempotency_key IS NOT NULL;

CREATE TABLE IF NOT EXISTS transaction_edits (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    txn_id     INTEGER NOT NULL REFERENCES transactions(id) ON DELETE CASCADE,
    user_id    INTEGER NOT NULL,
    before_json TEXT NOT NULL,
    after_json  TEXT NOT NULL,
    edited_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pending_actions (
    id          TEXT PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL,
    payload     TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','confirmed','cancelled','expired')),
    created_at  TEXT NOT NULL,
    expires_at  TEXT NOT NULL,
    resolved_at TEXT
);

CREATE TABLE IF NOT EXISTS revoked_tokens (
    jti        TEXT PRIMARY KEY,
    expires_at TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path: str):
        self.path = path
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=15, isolation_level=None, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 10000")
        return conn

    def init(self) -> None:
        with contextlib.closing(self._connect()) as conn:
            conn.executescript(SCHEMA)

    @contextlib.contextmanager
    def read(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            yield conn
        finally:
            conn.close()

    @contextlib.contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
            except BaseException:
                conn.execute("ROLLBACK")
                raise
            else:
                conn.execute("COMMIT")
        finally:
            conn.close()
