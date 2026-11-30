from app.nlp.parser import parse

CUSTS = [{"id": 1, "name": "Ramesh Kumar"}, {"id": 2, "name": "Sita Devi"}]


def test_parser_commands():
    cases = {
        "Add 500 rupees credit to Ramesh": ("add_credit", "500"),
        "Ramesh paid 300 rupees": ("add_payment", "300"),
        "Ramesh ki 500 rupees udhaar add cheyyi": ("add_credit", "500"),
        "रमेश की 500 रुपये उधार लिखो": ("add_credit", "500"),
        "Sita ne 200 jama kiye": ("add_payment", "200"),
    }
    for text, (intent, amount) in cases.items():
        p = parse(text, CUSTS)
        assert p.intent == intent, text
        assert str(p.amount) == amount, text


def test_parser_never_invents_missing_info():
    assert parse("Ramesh paid", CUSTS).amount is None
    p = parse("paid 300", CUSTS)
    assert p.customer_resolved is None
    assert parse("How much does Ramesh owe?", CUSTS).intent == "get_balance"
    assert parse("hello there", CUSTS).intent == "unknown"


def test_auth_required(client):
    assert client.get("/api/customers").status_code == 401
    assert client.post("/api/voice/interpret", json={"text": "x"}).status_code == 401


def test_signup_validation_and_login(client):
    assert client.post("/api/auth/signup", json={"email": "nope", "password": "Secret123"}).status_code == 422
    assert client.post("/api/auth/signup", json={"email": "a@b.co", "password": "short"}).status_code == 422
    assert client.post("/api/auth/signup", json={"email": "a@b.co", "password": "Secret123"}).status_code == 201
    assert client.post("/api/auth/signup", json={"email": "a@b.co", "password": "Secret123"}).status_code == 409
    assert client.post("/api/auth/login", json={"email": "a@b.co", "password": "wrong1234"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "a@b.co", "password": "Secret123"}).status_code == 200


def test_logout_revokes_token(authed):
    assert authed.get("/api/customers").status_code == 200
    assert authed.post("/api/auth/logout").status_code == 200
    assert authed.get("/api/customers").status_code == 401


def test_voice_never_saves_before_confirmation(authed):
    cid = authed.post("/api/customers", json={"name": "Ramesh Kumar"}).json()["id"]
    r = authed.post("/api/voice/interpret", json={"text": "Add 500 rupees credit to Ramesh"}).json()
    assert r["status"] == "confirm" and r["pending"]
    assert authed.get(f"/api/customers/{cid}").json()["customer"]["balance_paise"] == 0
    pid = r["pending"]["id"]
    done = authed.post("/api/voice/confirm", json={"pending_id": pid})
    assert done.status_code == 200 and done.json()["customer"]["balance_paise"] == 50000
    again = authed.post("/api/voice/confirm", json={"pending_id": pid}).json()  # double tap
    assert again["replayed"] is True
    assert authed.get(f"/api/customers/{cid}").json()["customer"]["balance_paise"] == 50000


def test_voice_cancel_saves_nothing_and_cannot_be_confirmed(authed):
    cid = authed.post("/api/customers", json={"name": "Sita Devi"}).json()["id"]
    pid = authed.post("/api/voice/interpret", json={"text": "Sita paid 200"}).json()["pending"]["id"]
    assert authed.post("/api/voice/cancel", json={"pending_id": pid}).status_code == 200
    assert authed.post("/api/voice/confirm", json={"pending_id": pid}).status_code >= 400
    assert authed.get(f"/api/customers/{cid}").json()["customer"]["balance_paise"] == 0


def test_voice_asks_follow_up_for_missing_amount_or_customer(authed):
    authed.post("/api/customers", json={"name": "Ramesh Kumar"})
    r = authed.post("/api/voice/interpret", json={"text": "Ramesh paid"}).json()
    assert r["status"] == "needs_info" and r["awaiting"] == "amount" and r["pending"] is None
    r = authed.post("/api/voice/interpret", json={"text": "paid 300"}).json()
    assert r["status"] == "needs_info" and r["awaiting"] == "customer"
    r2 = authed.post("/api/voice/interpret", json={"text": "300", "context": r["context"]}).json()
    assert r2["status"] != "done" and r2["pending"] is None or r2["status"] == "needs_info"


def test_spoken_yes_only_saves_when_enabled(authed):
    cid = authed.post("/api/customers", json={"name": "Ramesh Kumar"}).json()["id"]
    r = authed.post("/api/voice/interpret", json={"text": "Ramesh paid 100"}).json()
    authed.post("/api/voice/interpret", json={"text": "yes", "context": r["context"], "voice_confirm": False})
    assert authed.get(f"/api/customers/{cid}").json()["customer"]["balance_paise"] == 0
    authed.post("/api/voice/interpret", json={"text": "yes", "context": r["context"], "voice_confirm": True})
    assert authed.get(f"/api/customers/{cid}").json()["customer"]["balance_paise"] == -10000


def test_api_users_cannot_see_each_others_data(client):
    t1 = client.post("/api/auth/signup", json={"email": "one@x.com", "password": "Secret123"}).json()["token"]
    t2 = client.post("/api/auth/signup", json={"email": "two@x.com", "password": "Secret123"}).json()["token"]
    cid = client.post("/api/customers", json={"name": "Ravi"}, headers={"Authorization": f"Bearer {t1}"}).json()["id"]
    h2 = {"Authorization": f"Bearer {t2}"}
    assert client.get(f"/api/customers/{cid}", headers=h2).status_code == 404
    assert client.get("/api/customers", headers=h2).json()["items"] == []
    assert client.post("/api/transactions", json={"customer_id": cid, "type": "credit", "amount": "5"}, headers=h2).status_code == 404


def test_dashboard_and_report_figures_come_from_transactions(authed):
    cid = authed.post("/api/customers", json={"name": "Ravi"}).json()["id"]
    authed.post("/api/transactions", json={"customer_id": cid, "type": "credit", "amount": "1000"})
    authed.post("/api/transactions", json={"customer_id": cid, "type": "payment", "amount": "250.50"})
    o = authed.get("/api/dashboard/overview").json()
    assert (o["total_customers"], o["outstanding_paise"]) == (1, 74950)
    assert (o["today"]["credit_paise"], o["today"]["collections_paise"]) == (100000, 25050)
    rep = authed.get("/api/reports/summary").json()
    assert rep["totals"]["credit_paise"] == 100000 and rep["totals"]["payments_paise"] == 25050
    csv = authed.get("/api/reports/export?kind=transactions")
    assert csv.status_code == 200 and "Ravi" in csv.text


def test_public_sandbox_is_isolated(client):
    r = client.post("/api/public/demo/interpret", json={"text": "Add 500 credit to Ramesh"}).json()
    assert r["status"] == "confirm"
    c = client.post("/api/public/demo/confirm", json={"summary": r["pending"]["summary"], "log": []}).json()
    assert c["status"] == "done"
    fresh = client.get("/api/public/demo/customers").json()["customers"]
    assert next(x for x in fresh if x["name"] == "Ramesh Kumar")["balance_paise"] == 115000  # server state unchanged


def test_new_customer_name_kept_even_when_similar_customer_exists(authed):
    authed.post("/api/customers", json={"name": "Ravi Teja"})
    r = authed.post("/api/voice/interpret", json={"text": "Add a new customer named Ravi"}).json()
    assert r["status"] == "confirm" and r["pending"]["summary"]["customer_name"] == "Ravi"
    assert "Ravi Teja" in r["reply"]["text"]  # warns about the similar existing customer
    assert authed.post("/api/voice/confirm", json={"pending_id": r["pending"]["id"]}).status_code == 200
    names = [c["name"] for c in authed.get("/api/customers").json()["items"]]
    assert sorted(names) == ["Ravi", "Ravi Teja"]
    # exact duplicate is refused rather than silently created
    again = authed.post("/api/voice/interpret", json={"text": "Add a new customer named Ravi"}).json()
    assert again["status"] == "answer" and again["pending"] is None


def test_voice_duplicate_confirm_is_blocked_with_409(authed):
    authed.post("/api/customers", json={"name": "Sita Devi"})
    first = authed.post("/api/voice/interpret", json={"text": "Sita paid 200"}).json()["pending"]["id"]
    assert authed.post("/api/voice/confirm", json={"pending_id": first}).status_code == 200
    second = authed.post("/api/voice/interpret", json={"text": "Sita paid 200"}).json()["pending"]["id"]
    r = authed.post("/api/voice/confirm", json={"pending_id": second})
    assert r.status_code == 409 and r.json()["error"]["code"] == "possible_duplicate"
    assert authed.post("/api/voice/confirm", json={"pending_id": second, "allow_duplicate": True}).status_code == 200
