"""Dashboard, payments, analytics and CSV exports. Every figure is computed from stored rows."""
from __future__ import annotations

import csv
import io
import sqlite3
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any

from . import ledger
from .errors import bad_request
from .timeutil import day_bounds, local_today, range_bounds, to_local, utcnow

# "Sales" in BoltaLedger means goods sold on credit (udhaar given). Cash sales aren't tracked.


def _rows_in_range(conn: sqlite3.Connection, user_id: int, start: str | None, end: str | None) -> list[sqlite3.Row]:
    sql = (
        "SELECT t.id, t.customer_id, t.type, t.amount_paise, t.occurred_at, t.description, c.name AS customer_name "
        "FROM transactions t JOIN customers c ON c.id=t.customer_id "
        "WHERE t.user_id=? AND t.status='active'"
    )
    params: list[Any] = [user_id]
    if start:
        sql += " AND t.occurred_at >= ?"
        params.append(start)
    if end:
        sql += " AND t.occurred_at < ?"
        params.append(end)
    return conn.execute(sql + " ORDER BY t.occurred_at", params).fetchall()


def _totals(rows: list[sqlite3.Row]) -> dict[str, int]:
    credit = sum(r["amount_paise"] for r in rows if r["type"] == "credit")
    pay = sum(r["amount_paise"] for r in rows if r["type"] == "payment")
    adj = sum(r["amount_paise"] for r in rows if r["type"] == "adjustment")
    return {"credit_paise": credit, "payments_paise": pay, "adjustments_paise": adj, "count": len(rows)}


def outstanding_summary(customers: list[dict]) -> dict[str, int]:
    owing = [c for c in customers if c["balance_paise"] > 0]
    return {
        "outstanding_paise": sum(c["balance_paise"] for c in owing),
        "customers_owing": len(owing),
        "advance_paise": -sum(c["balance_paise"] for c in customers if c["balance_paise"] < 0),
    }


def daily_series(rows: list[sqlite3.Row], d_from: date, d_to: date, tz: timezone) -> list[dict]:
    buckets: dict[date, dict[str, int]] = defaultdict(lambda: {"credit_paise": 0, "payments_paise": 0, "count": 0})
    for r in rows:
        d = to_local(r["occurred_at"], tz).date()
        b = buckets[d]
        b["count"] += 1
        if r["type"] == "credit":
            b["credit_paise"] += r["amount_paise"]
        elif r["type"] == "payment":
            b["payments_paise"] += r["amount_paise"]
    out, d = [], d_from
    while d <= d_to:
        b = buckets.get(d, {"credit_paise": 0, "payments_paise": 0, "count": 0})
        out.append({"date": d.isoformat(), **b})
        d += timedelta(days=1)
    return out


def monthly_series(rows: list[sqlite3.Row], end_day: date, months: int, tz: timezone) -> list[dict]:
    keys: list[tuple[int, int]] = []
    y, m = end_day.year, end_day.month
    for _ in range(months):
        keys.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    keys.reverse()
    agg = {k: {"credit_paise": 0, "payments_paise": 0, "count": 0} for k in keys}
    for r in rows:
        d = to_local(r["occurred_at"], tz).date()
        k = (d.year, d.month)
        if k in agg:
            agg[k]["count"] += 1
            if r["type"] == "credit":
                agg[k]["credit_paise"] += r["amount_paise"]
            elif r["type"] == "payment":
                agg[k]["payments_paise"] += r["amount_paise"]
    return [{"month": f"{y:04d}-{m:02d}", **agg[(y, m)]} for (y, m) in keys]


def _month_start(d: date, back: int = 0) -> date:
    y, m = d.year, d.month - back
    while m <= 0:
        y, m = y - 1, m + 12
    return date(y, m, 1)


def overview(conn: sqlite3.Connection, user_id: int, tz: timezone, now: datetime | None = None) -> dict:
    now = now or utcnow()
    today = local_today(tz, now)
    customers = ledger.list_customers(conn, user_id, now=now)
    t_start, t_end = day_bounds(today, tz)
    today_rows = _rows_in_range(conn, user_id, t_start, t_end)
    today_tot = _totals(today_rows)

    month_first = date(today.year, today.month, 1)
    m_start, _ = day_bounds(month_first, tz)
    month_rows = _rows_in_range(conn, user_id, m_start, None)
    month_tot = _totals(month_rows)

    since = today - timedelta(days=29)
    s_start, _ = day_bounds(since, tz)
    six_back = _month_start(today, 5)
    six_start, _ = day_bounds(six_back, tz)
    rows_6m = _rows_in_range(conn, user_id, six_start, None)
    rows_30 = [r for r in rows_6m if r["occurred_at"] >= s_start]

    pending = sorted((c for c in customers if c["balance_paise"] > 0), key=lambda c: -c["balance_paise"])
    recent = ledger.list_transactions(conn, user_id, limit=8)["items"]
    has_demo = bool(conn.execute("SELECT 1 FROM customers WHERE user_id=? AND is_demo=1 LIMIT 1", (user_id,)).fetchone())
    has_real = bool(conn.execute("SELECT 1 FROM customers WHERE user_id=? AND is_demo=0 LIMIT 1", (user_id,)).fetchone())
    return {
        "as_of": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_customers": len(customers),
        **outstanding_summary(customers),
        "today": {
            "credit_paise": today_tot["credit_paise"],
            "collections_paise": today_tot["payments_paise"],
            "count": today_tot["count"],
        },
        "month": {
            "credit_paise": month_tot["credit_paise"],
            "collections_paise": month_tot["payments_paise"],
            "count": month_tot["count"],
        },
        "recent_transactions": recent,
        "pending_customers": pending[:6],
        "daily_30": daily_series(rows_30, since, today, tz),
        "monthly_6": monthly_series(rows_6m, today, 6, tz),
        "has_demo_data": has_demo,
        "has_own_data": has_real,
    }


def payments_overview(conn: sqlite3.Connection, user_id: int, now: datetime | None = None) -> dict:
    now = now or utcnow()
    customers = ledger.list_customers(conn, user_id, now=now)
    owing = sorted((c for c in customers if c["balance_paise"] > 0), key=lambda c: -c["balance_paise"])
    for c in owing:
        if c["last_txn_at"]:
            last = datetime.strptime(c["last_txn_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            c["days_since_activity"] = (now - last).days
        else:
            c["days_since_activity"] = None
    counts = defaultdict(int)
    for c in owing:
        counts[c["status"]] += 1
    return {
        "customers": owing,
        **outstanding_summary(customers),
        "status_counts": dict(counts),
        "overdue_after_days": ledger.OVERDUE_AFTER_DAYS,
    }


def summary_report(
    conn: sqlite3.Connection, user_id: int, d_from: date, d_to: date, tz: timezone, now: datetime | None = None
) -> dict:
    if d_from > d_to:
        raise bad_request("The start date must be before the end date.", fields={"from": "Must be before the end date."})
    if (d_to - d_from).days > 366:
        raise bad_request("Choose a range of one year or less.", fields={"from": "Choose a range of one year or less."})
    now = now or utcnow()
    start, end = range_bounds(d_from, d_to, tz)
    rows = _rows_in_range(conn, user_id, start, end)
    tot = _totals(rows)
    customers = ledger.list_customers(conn, user_id, now=now)
    top = sorted((c for c in customers if c["balance_paise"] > 0), key=lambda c: -c["balance_paise"])[:8]
    six_start, _ = day_bounds(_month_start(d_to, 5), tz)
    rows_6m = _rows_in_range(conn, user_id, six_start, range_bounds(None, d_to, tz)[1])
    rate = round(tot["payments_paise"] * 100 / tot["credit_paise"]) if tot["credit_paise"] else None
    return {
        "from": d_from.isoformat(),
        "to": d_to.isoformat(),
        "totals": {**tot, "net_change_paise": tot["credit_paise"] - tot["payments_paise"] + tot["adjustments_paise"]},
        "collection_rate_percent": rate,
        **outstanding_summary(customers),
        "daily": daily_series(rows, d_from, d_to, tz),
        "monthly": monthly_series(rows_6m, d_to, 6, tz),
        "top_outstanding": top,
    }


# ───────────────────────── CSV ─────────────────────────


def _safe(cell: Any) -> Any:
    """Neutralise spreadsheet formula injection in user-entered text."""
    if isinstance(cell, str) and cell[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + cell
    return cell


def _rupees(paise: int) -> str:
    sign = "-" if paise < 0 else ""
    p = abs(paise)
    return f"{sign}{p // 100}.{p % 100:02d}"


def _csv(header: list[str], rows: list[list[Any]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    for r in rows:
        w.writerow([_safe(c) for c in r])
    return "﻿" + buf.getvalue()  # BOM so Excel opens ₹ and Indian-language text correctly


def export_csv(
    conn: sqlite3.Connection, user_id: int, kind: str, d_from: date | None, d_to: date | None, tz: timezone
) -> str:
    if kind == "transactions":
        start, end = range_bounds(d_from, d_to, tz)
        items = ledger.list_transactions(conn, user_id, start=start, end=end, limit=500)
        rows, offset = list(items["items"]), 500
        while offset < items["total"]:
            more = ledger.list_transactions(conn, user_id, start=start, end=end, limit=500, offset=offset)
            rows += more["items"]
            offset += 500
        return _csv(
            ["Ref", "Date (local)", "Customer", "Type", "Amount (INR)", "Effect on balance (INR)", "Status", "Source", "Sample data", "Note"],
            [
                [
                    t["ref"],
                    to_local(t["occurred_at"], tz).strftime("%Y-%m-%d %H:%M"),
                    t["customer_name"],
                    t["type"],
                    _rupees(t["amount_paise"]),
                    _rupees(t["effect_paise"]),
                    t["status"],
                    t["source"],
                    "yes" if t["is_demo"] else "no",
                    t["description"],
                ]
                for t in rows
            ],
        )
    if kind == "outstanding":
        customers = ledger.list_customers(conn, user_id)
        owing = sorted((c for c in customers if c["balance_paise"] > 0), key=lambda c: -c["balance_paise"])
        return _csv(
            ["Customer", "Phone", "Total credit (INR)", "Total payments (INR)", "Outstanding (INR)", "Status", "Last activity (UTC)"],
            [
                [c["name"], c["phone"] or "", _rupees(c["total_credit_paise"]), _rupees(c["total_payments_paise"]),
                 _rupees(c["balance_paise"]), c["status"], c["last_txn_at"] or ""]
                for c in owing
            ],
        )
    if kind == "daily":
        if not d_from or not d_to:
            raise bad_request("Choose a start and end date.", fields={"from": "Required."})
        report = summary_report(conn, user_id, d_from, d_to, tz)
        return _csv(
            ["Date", "Credit sales (INR)", "Collections (INR)", "Entries"],
            [[d["date"], _rupees(d["credit_paise"]), _rupees(d["payments_paise"]), d["count"]] for d in report["daily"]],
        )
    raise bad_request("Unknown export type.", fields={"kind": "Use transactions, outstanding or daily."})


def export_all(conn: sqlite3.Connection, user_id: int) -> dict:
    profile = dict(conn.execute("SELECT * FROM profiles WHERE user_id=?", (user_id,)).fetchone())
    customers = [dict(r) for r in conn.execute("SELECT id,name,phone,notes,is_demo,created_at FROM customers WHERE user_id=?", (user_id,))]
    txns = [
        dict(r)
        for r in conn.execute(
            "SELECT id,customer_id,type,amount_paise,description,occurred_at,status,reversal_reason,source,is_demo,created_at "
            "FROM transactions WHERE user_id=? ORDER BY id",
            (user_id,),
        )
    ]
    return {"exported_at": utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), "profile": profile, "customers": customers, "transactions": txns}
