import pytest

from app import ledger
from app.errors import ApiError
from app.money import inr, to_paise


def test_to_paise_exact_and_validated():
    assert to_paise("500") == 50000
    assert to_paise("249.50") == 24950
    assert to_paise("0.1") + to_paise("0.2") == to_paise("0.3")  # no float drift
    for bad in ["", "abc", "0", "-5", "1.234", None, True, "1e400", "NaN", 10**9]:
        with pytest.raises(ApiError):
            to_paise(bad)
    assert to_paise("-5", allow_negative=True) == -500


def test_inr_indian_grouping():
    assert inr(123456700) == "₹12,34,567"
    assert inr(24950) == "₹249.50"
    assert inr(0) == "₹0"


def _cust(db, uid, name="Ramesh"):
    with db.tx() as c:
        return ledger.create_customer(c, uid, name)["id"]


def _add(db, uid, cid, t, rupees, **kw):
    with db.tx() as c:
        return ledger.create_transaction(c, uid, customer_id=cid, type_=t, amount_paise=to_paise(rupees, allow_negative=t == "adjustment"), **kw)


def bal(db, uid, cid):
    with db.read() as c:
        return ledger.get_customer(c, uid, cid)["balance_paise"]


def test_balance_is_credit_minus_payments(db, uid):
    cid = _cust(db, uid)
    _add(db, uid, cid, "credit", "1000")
    _add(db, uid, cid, "credit", "500.50", allow_duplicate=True)
    _add(db, uid, cid, "payment", "300")
    assert bal(db, uid, cid) == 100000 + 50050 - 30000
    with db.read() as c:
        cu = ledger.get_customer(c, uid, cid)
    assert (cu["total_credit_paise"], cu["total_payments_paise"]) == (150050, 30000)


def test_overpayment_becomes_advance_negative_balance(db, uid):
    cid = _cust(db, uid)
    _add(db, uid, cid, "credit", "100")
    _add(db, uid, cid, "payment", "250")
    assert bal(db, uid, cid) == -15000


def test_adjustment_signed(db, uid):
    cid = _cust(db, uid)
    _add(db, uid, cid, "credit", "100")
    _add(db, uid, cid, "adjustment", "-30")
    assert bal(db, uid, cid) == 7000
    _add(db, uid, cid, "adjustment", "5")
    assert bal(db, uid, cid) == 7500


def test_reverse_removes_effect_keeps_history_and_cannot_edit(db, uid):
    cid = _cust(db, uid)
    t, _ = _add(db, uid, cid, "credit", "400")
    with db.tx() as c:
        r = ledger.reverse_transaction(c, uid, t["id"], "mistake")
    assert r["status"] == "reversed" and bal(db, uid, cid) == 0
    with db.read() as c:
        assert ledger.list_transactions(c, uid, customer_id=cid)["total"] == 1
    with pytest.raises(ApiError) as e, db.tx() as c:
        ledger.update_transaction(c, uid, t["id"], {"amount_paise": 100}, __import__("datetime").timezone.utc)
    assert e.value.code == "already_reversed"
    with pytest.raises(ApiError), db.tx() as c:
        ledger.reverse_transaction(c, uid, t["id"])


def test_edit_updates_balance(db, uid):
    import datetime
    cid = _cust(db, uid)
    t, _ = _add(db, uid, cid, "credit", "400")
    with db.tx() as c:
        ledger.update_transaction(c, uid, t["id"], {"amount_paise": 25000}, datetime.timezone.utc)
    assert bal(db, uid, cid) == 25000


def test_duplicate_guard_and_idempotency(db, uid):
    cid = _cust(db, uid)
    _add(db, uid, cid, "credit", "500")
    with pytest.raises(ApiError) as e:
        _add(db, uid, cid, "credit", "500")
    assert e.value.code == "possible_duplicate"
    _add(db, uid, cid, "credit", "500", allow_duplicate=True)
    assert bal(db, uid, cid) == 100000
    a, replay_a = _add(db, uid, cid, "payment", "10", idempotency_key="k1")
    b, replay_b = _add(db, uid, cid, "payment", "10", idempotency_key="k1")
    assert not replay_a and replay_b and a["id"] == b["id"]
    assert bal(db, uid, cid) == 100000 - 1000


def test_rejects_bad_amounts_and_missing_customer(db, uid):
    cid = _cust(db, uid)
    with pytest.raises(ApiError), db.tx() as c:
        ledger.create_transaction(c, uid, customer_id=cid, type_="credit", amount_paise=0)
    with pytest.raises(ApiError), db.tx() as c:
        ledger.create_transaction(c, uid, customer_id=cid, type_="payment", amount_paise=-5)
    with pytest.raises(ApiError), db.tx() as c:
        ledger.create_transaction(c, uid, customer_id=999, type_="credit", amount_paise=100)


def test_failed_transaction_rolls_back(db, uid):
    cid = _cust(db, uid)
    with pytest.raises(RuntimeError), db.tx() as c:
        ledger.create_transaction(c, uid, customer_id=cid, type_="credit", amount_paise=100)
        raise RuntimeError("boom")
    assert bal(db, uid, cid) == 0


def test_users_are_isolated(db, uid):
    with db.tx() as c:
        other = c.execute("INSERT INTO users (email,password_hash,created_at) VALUES ('b@x.com','x','2026-01-01T00:00:00Z')").lastrowid
    cid = _cust(db, uid)
    with pytest.raises(ApiError), db.read() as c:
        ledger.get_customer(c, other, cid)
    with pytest.raises(ApiError), db.tx() as c:
        ledger.create_transaction(c, other, customer_id=cid, type_="credit", amount_paise=100)


def test_duplicate_customer_names_and_delete_confirmation(db, uid):
    cid = _cust(db, uid, "Sita")
    with pytest.raises(ApiError) as e, db.tx() as c:
        ledger.create_customer(c, uid, "sita")
    assert e.value.code == "customer_exists"
    _add(db, uid, cid, "credit", "10")
    with pytest.raises(ApiError) as e, db.tx() as c:
        ledger.delete_customer(c, uid, cid, confirmed=False)
    assert e.value.code == "confirmation_required"
    with db.tx() as c:
        ledger.delete_customer(c, uid, cid, confirmed=True)
