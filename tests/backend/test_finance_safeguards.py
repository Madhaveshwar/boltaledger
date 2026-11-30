import threading
from datetime import timezone

import pytest

from app import ledger, voice
from app.errors import ApiError
from app.money import to_paise


def _setup(db, uid):
    with db.tx() as c:
        return ledger.create_customer(c, uid, "Ramesh Kumar")["id"]


def test_many_small_amounts_sum_exactly(db, uid):
    cid = _setup(db, uid)
    with db.tx() as c:
        for _ in range(100):
            ledger.create_transaction(c, uid, customer_id=cid, type_="credit", amount_paise=to_paise("0.10"), allow_duplicate=True)
        for _ in range(100):
            ledger.create_transaction(c, uid, customer_id=cid, type_="payment", amount_paise=to_paise("0.10"), allow_duplicate=True)
    with db.read() as c:
        assert ledger.get_customer(c, uid, cid)["balance_paise"] == 0


def test_edit_type_flips_balance_effect(db, uid):
    cid = _setup(db, uid)
    with db.tx() as c:
        t, _ = ledger.create_transaction(c, uid, customer_id=cid, type_="credit", amount_paise=10000)
        ledger.update_transaction(c, uid, t["id"], {"type": "payment"}, timezone.utc)
        assert ledger.get_customer(c, uid, cid)["balance_paise"] == -10000


def test_reversed_entries_excluded_from_totals_and_reports(db, uid):
    from app import reports
    from datetime import timezone as tz
    cid = _setup(db, uid)
    with db.tx() as c:
        a, _ = ledger.create_transaction(c, uid, customer_id=cid, type_="credit", amount_paise=50000)
        ledger.create_transaction(c, uid, customer_id=cid, type_="credit", amount_paise=20000, allow_duplicate=True)
        ledger.reverse_transaction(c, uid, a["id"])
    with db.read() as c:
        cu = ledger.get_customer(c, uid, cid)
        ov = reports.overview(c, uid, tz.utc)
    assert cu["total_credit_paise"] == 20000 and cu["balance_paise"] == 20000
    assert ov["outstanding_paise"] == 20000 and ov["today"]["credit_paise"] == 20000


def test_concurrent_double_confirm_books_once(db, uid):
    cid = _setup(db, uid)
    from app.nlp.llm import Providers

    class S:
        gemini_api_key = openai_api_key = None
        gemini_model = whisper_model = ""

    r = voice.interpret(db, uid, "Ramesh paid 700", "en", None, Providers(S), timezone.utc)
    pid = r["pending"]["id"]
    results = []

    def go():
        try:
            with db.tx() as c:
                results.append(voice.confirm_pending(c, uid, pid, timezone.utc))
        except ApiError as e:
            results.append(e)

    ts = [threading.Thread(target=go) for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    with db.read() as c:
        assert ledger.list_transactions(c, uid, customer_id=cid)["total"] == 1
        assert ledger.get_customer(c, uid, cid)["balance_paise"] == -70000


def test_pending_cannot_be_confirmed_by_another_user(db, uid):
    _setup(db, uid)
    from app.nlp.llm import Providers

    class S:
        gemini_api_key = openai_api_key = None
        gemini_model = whisper_model = ""

    pid = voice.interpret(db, uid, "Ramesh paid 10", "en", None, Providers(S), timezone.utc)["pending"]["id"]
    with db.tx() as c:
        other = c.execute("INSERT INTO users (email,password_hash,created_at) VALUES ('z@x.com','x','2026-01-01T00:00:00Z')").lastrowid
    with pytest.raises(ApiError), db.tx() as c:
        voice.confirm_pending(c, other, pid, timezone.utc)
