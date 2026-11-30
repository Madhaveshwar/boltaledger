"""Sample ("demo") data. Everything written here is flagged is_demo=1 so the UI can label it and
the owner can remove it with one click without touching real entries."""
from __future__ import annotations

import random
import sqlite3
from datetime import datetime, timedelta, timezone

from . import ledger
from .timeutil import iso, utcnow

# (name, phone, typical credit sizes, items they usually buy)
_CUSTOMERS = [
    ("Ramesh Kumar", "+919845012345", (150, 900), ["rice 10kg", "oil & dal", "monthly groceries", "sugar, tea"]),
    ("Sita Devi", "+919848011122", (80, 450), ["vegetables", "milk & curd", "atta"]),
    ("Venkat Rao", "+919440123456", (300, 1800), ["monthly groceries", "festival shopping", "rice 25kg"]),
    ("Lakshmi Narayana", None, (120, 700), ["dal & spices", "oil"]),
    ("Anita Sharma", "+919911223344", (90, 600), ["snacks", "milk", "biscuits"]),
    ("Mohammed Irfan", "+919030445566", (200, 1200), ["groceries", "dry fruits", "rice"]),
    ("Ravi Teja", "+919666778899", (60, 350), ["cold drinks", "chips"]),
    ("Kavitha Reddy", "+919700112233", (150, 950), ["monthly groceries", "pooja items"]),
    ("Suresh Babu", None, (100, 500), ["tea powder", "sugar"]),
    ("Pooja Gupta", "+919876543210", (70, 400), ["vegetables", "bread & eggs"]),
    ("Narsimha Chary", "+919848099887", (250, 1500), ["rice", "oil", "pulses"]),
    ("Fatima Begum", "+919121334455", (80, 520), ["milk", "atta", "spices"]),
]

# Mix of customers: some settle up, some owe a lot, a few are overdue.
_PROFILE = {
    "Ramesh Kumar": ("owes", 5), "Sita Devi": ("pays", 6), "Venkat Rao": ("overdue", 4),
    "Lakshmi Narayana": ("pays", 3), "Anita Sharma": ("owes", 4), "Mohammed Irfan": ("owes", 6),
    "Ravi Teja": ("settled", 3), "Kavitha Reddy": ("partial", 5), "Suresh Babu": ("overdue", 3),
    "Pooja Gupta": ("pays", 4), "Narsimha Chary": ("partial", 5), "Fatima Begum": ("settled", 4),
}


def has_demo_data(conn: sqlite3.Connection, user_id: int) -> bool:
    return bool(conn.execute("SELECT 1 FROM customers WHERE user_id=? AND is_demo=1 LIMIT 1", (user_id,)).fetchone())


def seed_demo(conn: sqlite3.Connection, user_id: int, tz: timezone, now: datetime | None = None) -> dict:
    """Idempotent-ish: skips names the user already has. Deterministic (fixed RNG seed)."""
    now = now or utcnow()
    rng = random.Random(2026)
    added_customers = added_txns = 0
    for name, phone, (lo, hi), items in _CUSTOMERS:
        if ledger.find_customer_by_name(conn, user_id, name):
            continue
        cust = ledger.create_customer(conn, user_id, name, phone, None, is_demo=True)
        added_customers += 1
        mode, n_credits = _PROFILE[name]
        events: list[tuple[datetime, str, int, str]] = []
        span = 55 if mode != "overdue" else 80
        recent_floor = 0 if mode != "overdue" else 38  # overdue customers have been quiet for 5+ weeks
        credit_total = 0
        for i in range(n_credits):
            days_ago = rng.randint(recent_floor, span) if i else rng.randint(max(recent_floor, 0), min(span, 12 + recent_floor))
            amount = rng.randrange(lo, hi + 1, 10)
            when = now - timedelta(days=days_ago, hours=rng.randint(0, 9), minutes=rng.randint(0, 59))
            events.append((when, "credit", amount, rng.choice(items)))
            credit_total += amount
        events.sort(key=lambda e: e[0])
        pay_target = {"owes": 0.25, "pays": 0.85, "overdue": 0.3, "settled": 1.0, "partial": 0.55}[mode]
        to_pay = int(credit_total * pay_target)
        first_credit_at = events[0][0]
        while to_pay > 0:
            chunk = min(to_pay, max(50, rng.randrange(100, 700, 10)))
            low = max(1, (now - first_credit_at).days - 1)
            earliest = now - timedelta(days=low)
            span_days = max(1, (now - earliest).days)
            pay_day = earliest + timedelta(days=rng.randint(0, span_days - 1 if span_days > 1 else 0), hours=rng.randint(1, 10))
            if mode == "overdue" and pay_day > now - timedelta(days=36):
                pay_day = now - timedelta(days=rng.randint(36, 60))
            if pay_day <= first_credit_at:
                pay_day = first_credit_at + timedelta(hours=3)
            if pay_day > now:
                pay_day = now - timedelta(minutes=30)
            events.append((pay_day, "payment", chunk, "cash" if rng.random() < 0.6 else "UPI"))
            to_pay -= chunk
        for when, kind, amount, note in sorted(events, key=lambda e: e[0]):
            ledger.create_transaction(
                conn,
                user_id,
                customer_id=cust["id"],
                type_=kind,
                amount_paise=amount * 100,
                description=note,
                occurred_at=iso(min(when, now)),
                tz=tz,
                source="demo",
                allow_duplicate=True,
                is_demo=True,
                now=now,
            )
            added_txns += 1
    # A couple of entries today so "Today" cards are alive on first launch.
    names_today = [("Sita Devi", "credit", 180, "vegetables"), ("Ramesh Kumar", "payment", 300, "cash"), ("Anita Sharma", "credit", 240, "milk & snacks")]
    for name, kind, amount, note in names_today:
        row = ledger.find_customer_by_name(conn, user_id, name)
        if row and row["is_demo"] and not conn.execute(
            "SELECT 1 FROM transactions WHERE customer_id=? AND source='demo' AND occurred_at >= ? LIMIT 1",
            (row["id"], iso(now.replace(hour=0, minute=0, second=0) - timedelta(hours=6))),
        ).fetchone():
            ledger.create_transaction(
                conn, user_id, customer_id=row["id"], type_=kind, amount_paise=amount * 100, description=note,
                occurred_at=iso(now - timedelta(minutes=random.Random(name).randint(20, 200))), tz=tz,
                source="demo", allow_duplicate=True, is_demo=True, now=now,
            )
            added_txns += 1
    return {"customers_added": added_customers, "transactions_added": added_txns}


def clear_demo(conn: sqlite3.Connection, user_id: int) -> dict:
    """Remove sample data. Real transactions a user added to a sample customer are kept by moving
    that customer to 'real' data (the customer is un-flagged) — we never silently delete real entries."""
    # Demo customers with real entries are kept (un-flagged), with only their sample entries removed.
    keep = conn.execute(
        "SELECT DISTINCT c.id FROM customers c JOIN transactions t ON t.customer_id=c.id "
        "WHERE c.user_id=? AND c.is_demo=1 AND t.is_demo=0",
        (user_id,),
    ).fetchall()
    kept_ids = [r["id"] for r in keep]
    if kept_ids:
        marks = ",".join("?" * len(kept_ids))
        conn.execute(f"DELETE FROM transactions WHERE user_id=? AND is_demo=1 AND customer_id IN ({marks})", [user_id, *kept_ids])
        conn.execute(f"UPDATE customers SET is_demo=0 WHERE user_id=? AND id IN ({marks})", [user_id, *kept_ids])
    removed = conn.execute("DELETE FROM customers WHERE user_id=? AND is_demo=1", (user_id,)).rowcount
    return {"customers_removed": removed, "customers_kept_with_real_entries": len(kept_ids)}
