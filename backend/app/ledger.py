"""Ledger service: customers, transactions and balances.

Balance rule (per customer):
    outstanding = Σ credit given − Σ payments received + Σ adjustments     (active entries only)
Adjustments are signed: + raises what the customer owes, − lowers it. Reversed entries are
kept for the audit trail but excluded from every total.
"""
from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

from .errors import ApiError, bad_request, conflict, not_found
from .money import to_paise
from .timeutil import iso, parse_occurred_at, utcnow

DUPLICATE_WINDOW_SECONDS = 60
OVERDUE_AFTER_DAYS = 30
TXN_TYPES = ("credit", "payment", "adjustment")

_BALANCE_SELECT = """
SELECT c.id, c.name, c.phone, c.notes, c.is_demo, c.created_at,
  COALESCE(SUM(CASE WHEN t.status='active' AND t.type='credit'     THEN t.amount_paise END),0) AS total_credit,
  COALESCE(SUM(CASE WHEN t.status='active' AND t.type='payment'    THEN t.amount_paise END),0) AS total_payments,
  COALESCE(SUM(CASE WHEN t.status='active' AND t.type='adjustment' THEN t.amount_paise END),0) AS total_adjustments,
  COUNT(CASE WHEN t.status='active' THEN 1 END) AS txn_count,
  MAX(CASE WHEN t.status='active' THEN t.occurred_at END) AS last_txn_at,
  MAX(CASE WHEN t.status='active' AND t.type='payment' THEN t.occurred_at END) AS last_payment_at
FROM customers c
LEFT JOIN transactions t ON t.customer_id = c.id AND t.user_id = c.user_id
WHERE c.user_id = ?
"""


def balance_of(total_credit: int, total_payments: int, total_adjustments: int = 0) -> int:
    return total_credit - total_payments + total_adjustments


def collection_status(balance: int, total_payments: int, last_txn_at: str | None, now: datetime) -> str:
    if balance < 0:
        return "advance"
    if balance == 0:
        return "settled"
    if last_txn_at:
        last = datetime.strptime(last_txn_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        if (now - last).days >= OVERDUE_AFTER_DAYS:
            return "overdue"
    return "partial" if total_payments > 0 else "pending"


def _customer_row(r: sqlite3.Row, now: datetime) -> dict[str, Any]:
    bal = balance_of(r["total_credit"], r["total_payments"], r["total_adjustments"])
    return {
        "id": r["id"],
        "name": r["name"],
        "phone": r["phone"],
        "notes": r["notes"],
        "is_demo": bool(r["is_demo"]),
        "created_at": r["created_at"],
        "total_credit_paise": r["total_credit"],
        "total_payments_paise": r["total_payments"],
        "total_adjustments_paise": r["total_adjustments"],
        "balance_paise": bal,
        "txn_count": r["txn_count"],
        "last_txn_at": r["last_txn_at"],
        "last_payment_at": r["last_payment_at"],
        "status": collection_status(bal, r["total_payments"], r["last_txn_at"], now),
    }


def _like(q: str) -> str:
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


# ───────────────────────── customers ─────────────────────────


def clean_name(name: object) -> str:
    name = re.sub(r"\s+", " ", str(name or "")).strip()
    if not name:
        raise bad_request("Enter the customer's name.", fields={"name": "Enter the customer's name."})
    if len(name) > 80:
        raise bad_request("Keep the name under 80 characters.", fields={"name": "Keep the name under 80 characters."})
    return name


def clean_phone(phone: object) -> str | None:
    if phone is None or str(phone).strip() == "":
        return None
    digits = re.sub(r"[\s\-()]", "", str(phone))
    if not re.fullmatch(r"\+?\d{7,15}", digits):
        msg = "Enter a valid phone number (7–15 digits)."
        raise bad_request(msg, fields={"phone": msg})
    return digits


def list_customers(conn: sqlite3.Connection, user_id: int, q: str | None = None, now: datetime | None = None) -> list[dict]:
    now = now or utcnow()
    sql, params = _BALANCE_SELECT, [user_id]
    if q and q.strip():
        sql += " AND (c.name LIKE ? ESCAPE '\\' OR COALESCE(c.phone,'') LIKE ? ESCAPE '\\')"
        params += [_like(q.strip()), _like(q.strip())]
    sql += " GROUP BY c.id ORDER BY c.name COLLATE NOCASE"
    return [_customer_row(r, now) for r in conn.execute(sql, params)]


def get_customer(conn: sqlite3.Connection, user_id: int, customer_id: int, now: datetime | None = None) -> dict:
    row = conn.execute(_BALANCE_SELECT + " AND c.id = ? GROUP BY c.id", (user_id, customer_id)).fetchone()
    if not row:
        raise not_found("Customer")
    return _customer_row(row, now or utcnow())


def find_customer_by_name(conn: sqlite3.Connection, user_id: int, name: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM customers WHERE user_id=? AND lower(name)=lower(?)", (user_id, name)
    ).fetchone()


def create_customer(
    conn: sqlite3.Connection,
    user_id: int,
    name: object,
    phone: object = None,
    notes: object = None,
    *,
    is_demo: bool = False,
) -> dict:
    name = clean_name(name)
    phone = clean_phone(phone)
    if find_customer_by_name(conn, user_id, name):
        raise conflict(
            "customer_exists",
            f"You already have a customer named {name}. Add a surname or area to tell them apart.",
        )
    stamp = iso(utcnow())
    cur = conn.execute(
        "INSERT INTO customers (user_id,name,phone,notes,is_demo,created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
        (user_id, name, phone, (str(notes).strip() or None) if notes else None, int(is_demo), stamp, stamp),
    )
    return get_customer(conn, user_id, cur.lastrowid)


def update_customer(conn: sqlite3.Connection, user_id: int, customer_id: int, data: dict) -> dict:
    current = get_customer(conn, user_id, customer_id)
    name = clean_name(data["name"]) if "name" in data else current["name"]
    phone = clean_phone(data["phone"]) if "phone" in data else current["phone"]
    if "notes" in data:
        notes = (str(data["notes"]).strip() or None) if data["notes"] else None
    else:
        notes = current["notes"]
    other = find_customer_by_name(conn, user_id, name)
    if other and other["id"] != customer_id:
        raise conflict("customer_exists", f"You already have a customer named {name}.")
    conn.execute(
        "UPDATE customers SET name=?, phone=?, notes=?, updated_at=? WHERE id=? AND user_id=?",
        (name, phone, notes, iso(utcnow()), customer_id, user_id),
    )
    return get_customer(conn, user_id, customer_id)


def delete_customer(conn: sqlite3.Connection, user_id: int, customer_id: int, confirmed: bool) -> None:
    cust = get_customer(conn, user_id, customer_id)
    has_rows = conn.execute("SELECT 1 FROM transactions WHERE customer_id=? AND user_id=? LIMIT 1", (customer_id, user_id)).fetchone()
    if has_rows and not confirmed:
        raise conflict(
            "confirmation_required",
            f"Deleting {cust['name']} also deletes their transaction history. Confirm to continue.",
        )
    conn.execute("DELETE FROM customers WHERE id=? AND user_id=?", (customer_id, user_id))


# ───────────────────────── transactions ─────────────────────────

_TXN_SELECT = """
SELECT t.*, c.name AS customer_name
FROM transactions t JOIN customers c ON c.id = t.customer_id
"""


def txn_ref(txn_id: int) -> str:
    return f"BL-{txn_id:05d}"


def _txn_row(r: sqlite3.Row) -> dict[str, Any]:
    signed = r["amount_paise"] if r["type"] in ("credit", "adjustment") else -r["amount_paise"]
    return {
        "id": r["id"],
        "ref": txn_ref(r["id"]),
        "customer_id": r["customer_id"],
        "customer_name": r["customer_name"],
        "type": r["type"],
        "amount_paise": r["amount_paise"],
        "effect_paise": signed,  # change this entry makes to what the customer owes
        "description": r["description"],
        "occurred_at": r["occurred_at"],
        "status": r["status"],
        "reversed_at": r["reversed_at"],
        "reversal_reason": r["reversal_reason"],
        "source": r["source"],
        "is_demo": bool(r["is_demo"]),
        "created_at": r["created_at"],
        "updated_at": r["updated_at"],
    }


def get_transaction(conn: sqlite3.Connection, user_id: int, txn_id: int) -> dict:
    row = conn.execute(_TXN_SELECT + " WHERE t.id=? AND t.user_id=?", (txn_id, user_id)).fetchone()
    if not row:
        raise not_found("Transaction")
    out = _txn_row(row)
    edits = conn.execute(
        "SELECT before_json, after_json, edited_at FROM transaction_edits WHERE txn_id=? AND user_id=? ORDER BY id",
        (txn_id, user_id),
    ).fetchall()
    out["edits"] = [
        {"before": json.loads(e["before_json"]), "after": json.loads(e["after_json"]), "edited_at": e["edited_at"]}
        for e in edits
    ]
    return out


def _clean_description(desc: object) -> str:
    desc = re.sub(r"\s+", " ", str(desc or "")).strip()
    if len(desc) > 200:
        raise bad_request("Keep the note under 200 characters.", fields={"description": "Keep the note under 200 characters."})
    return desc


def validate_amount_for_type(type_: str, amount_paise: int) -> None:
    if type_ not in TXN_TYPES:
        raise bad_request("Choose credit, payment or adjustment.", fields={"type": "Choose credit, payment or adjustment."})
    if type_ in ("credit", "payment") and amount_paise <= 0:
        raise bad_request("Amount must be more than zero.", fields={"amount": "Amount must be more than zero."})
    if amount_paise == 0:
        raise bad_request("Amount must be more than zero.", fields={"amount": "Amount must be more than zero."})


def create_transaction(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    customer_id: int,
    type_: str,
    amount_paise: int,
    description: object = "",
    occurred_at: str | None = None,
    tz: timezone = timezone.utc,
    source: str = "manual",
    idempotency_key: str | None = None,
    allow_duplicate: bool = False,
    is_demo: bool = False,
    now: datetime | None = None,
) -> tuple[dict, bool]:
    """Insert one ledger entry. Returns (transaction, replayed).

    `replayed` is True when the same idempotency key was already saved: the original entry is
    returned and nothing new is written, so a double-click or a retried request can't double-book.
    Must be called inside Database.tx().
    """
    now = now or utcnow()
    validate_amount_for_type(type_, amount_paise)
    cust = conn.execute("SELECT id, name FROM customers WHERE id=? AND user_id=?", (customer_id, user_id)).fetchone()
    if not cust:
        raise not_found("Customer")

    if idempotency_key:
        existing = conn.execute(
            _TXN_SELECT + " WHERE t.user_id=? AND t.idempotency_key=?", (user_id, idempotency_key)
        ).fetchone()
        if existing:
            return _txn_row(existing), True

    desc = _clean_description(description)
    when = parse_occurred_at(occurred_at, tz, now)

    if not allow_duplicate:
        cutoff = iso(now - timedelta(seconds=DUPLICATE_WINDOW_SECONDS))
        dup = conn.execute(
            "SELECT id FROM transactions WHERE user_id=? AND customer_id=? AND type=? AND amount_paise=? "
            "AND status='active' AND created_at >= ? LIMIT 1",
            (user_id, customer_id, type_, amount_paise, cutoff),
        ).fetchone()
        if dup:
            raise conflict(
                "possible_duplicate",
                f"An identical entry for {cust['name']} was saved a moment ago. Save again only if it's a separate transaction.",
                existing_id=dup["id"],
            )

    stamp = iso(now)
    cur = conn.execute(
        "INSERT INTO transactions (user_id,customer_id,type,amount_paise,description,occurred_at,status,source,is_demo,"
        "idempotency_key,created_at,updated_at) VALUES (?,?,?,?,?,?,'active',?,?,?,?,?)",
        (user_id, customer_id, type_, amount_paise, desc, when, source, int(is_demo), idempotency_key, stamp, stamp),
    )
    row = conn.execute(_TXN_SELECT + " WHERE t.id=?", (cur.lastrowid,)).fetchone()
    return _txn_row(row), False


def update_transaction(
    conn: sqlite3.Connection,
    user_id: int,
    txn_id: int,
    changes: dict,
    tz: timezone,
    now: datetime | None = None,
) -> dict:
    now = now or utcnow()
    current = get_transaction(conn, user_id, txn_id)
    if current["status"] != "active":
        raise conflict("already_reversed", "This entry has been reversed and can no longer be edited.")

    new_type = changes.get("type", current["type"])
    if "type" in changes:
        if current["type"] == "adjustment" or new_type == "adjustment":
            raise bad_request("An adjustment can't be changed into another type.", fields={"type": "Not allowed."})
    new_amount = changes.get("amount_paise", current["amount_paise"])
    validate_amount_for_type(new_type, new_amount)
    new_desc = _clean_description(changes["description"]) if "description" in changes else current["description"]
    new_when = parse_occurred_at(changes["occurred_at"], tz, now) if changes.get("occurred_at") else current["occurred_at"]

    before = {k: current[k] for k in ("type", "amount_paise", "description", "occurred_at")}
    after = {"type": new_type, "amount_paise": new_amount, "description": new_desc, "occurred_at": new_when}
    if before == after:
        return current
    conn.execute(
        "UPDATE transactions SET type=?, amount_paise=?, description=?, occurred_at=?, updated_at=? WHERE id=? AND user_id=?",
        (new_type, new_amount, new_desc, new_when, iso(now), txn_id, user_id),
    )
    conn.execute(
        "INSERT INTO transaction_edits (txn_id,user_id,before_json,after_json,edited_at) VALUES (?,?,?,?,?)",
        (txn_id, user_id, json.dumps(before), json.dumps(after), iso(now)),
    )
    return get_transaction(conn, user_id, txn_id)


def reverse_transaction(
    conn: sqlite3.Connection, user_id: int, txn_id: int, reason: object = "", now: datetime | None = None
) -> dict:
    now = now or utcnow()
    current = get_transaction(conn, user_id, txn_id)
    if current["status"] == "reversed":
        raise conflict("already_reversed", "This entry is already reversed.")
    reason = _clean_description(reason)
    conn.execute(
        "UPDATE transactions SET status='reversed', reversed_at=?, reversal_reason=?, updated_at=? WHERE id=? AND user_id=?",
        (iso(now), reason or None, iso(now), txn_id, user_id),
    )
    return get_transaction(conn, user_id, txn_id)


def list_transactions(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    q: str | None = None,
    type_: str | None = None,
    status: str | None = None,
    customer_id: int | None = None,
    start: str | None = None,
    end: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict:
    where, params = ["t.user_id = ?"], [user_id]
    if q and q.strip():
        qs = q.strip()
        m = re.fullmatch(r"(?:bl-?)?0*(\d+)", qs.lower())
        clause = "c.name LIKE ? ESCAPE '\\' OR t.description LIKE ? ESCAPE '\\'"
        params += [_like(qs), _like(qs)]
        if m:
            clause += " OR t.id = ?"
            params.append(int(m.group(1)))
        where.append(f"({clause})")
    if type_:
        if type_ not in TXN_TYPES:
            raise bad_request("Unknown transaction type.", fields={"type": "Unknown transaction type."})
        where.append("t.type = ?")
        params.append(type_)
    if status:
        if status not in ("active", "reversed"):
            raise bad_request("Unknown status.", fields={"status": "Unknown status."})
        where.append("t.status = ?")
        params.append(status)
    if customer_id:
        where.append("t.customer_id = ?")
        params.append(customer_id)
    if start:
        where.append("t.occurred_at >= ?")
        params.append(start)
    if end:
        where.append("t.occurred_at < ?")
        params.append(end)
    clause = " AND ".join(where)
    base = f"FROM transactions t JOIN customers c ON c.id=t.customer_id WHERE {clause}"
    total = conn.execute(f"SELECT COUNT(*) {base}", params).fetchone()[0]
    sums = conn.execute(
        f"SELECT COALESCE(SUM(CASE WHEN t.status='active' AND t.type='credit' THEN t.amount_paise END),0) AS cr, "
        f"COALESCE(SUM(CASE WHEN t.status='active' AND t.type='payment' THEN t.amount_paise END),0) AS pay {base}",
        params,
    ).fetchone()
    limit = max(1, min(int(limit), 500))
    rows = conn.execute(
        _TXN_SELECT + f" WHERE {clause} ORDER BY t.occurred_at DESC, t.id DESC LIMIT ? OFFSET ?",
        params + [limit, max(0, int(offset))],
    ).fetchall()
    return {
        "items": [_txn_row(r) for r in rows],
        "total": total,
        "limit": limit,
        "offset": max(0, int(offset)),
        "totals": {"credit_paise": sums["cr"], "payments_paise": sums["pay"]},
    }
