"""Strict language-matched replies: Telugu/Hindi modes answer in native script, Tanglish/Hinglish in romanized mixed
language (but speak native script), English in English. Also covers the server speech fallback endpoint."""
import re

import pytest

from app.nlp import messages
from app.nlp.messages import msg
from app.nlp.translit import to_native

TE = re.compile(r"[ఀ-౿]")
HI = re.compile(r"[ऀ-ॿ]")
# letters that may legitimately appear in a Telugu/Hindi sentence: customer names only (checked separately)
LATIN_WORD = re.compile(r"[A-Za-z]{2,}")


def _words_outside(text, allowed):
    return [w for w in LATIN_WORD.findall(text) if w not in allowed]


KEYS = sorted(messages.T)
KW = dict(name="Ramesh", names="Ramesh, Sita", amt_p=50000, bal_p=120000, adv_p=10000, owed_p=10000, over_p=40000, coll_p=20000, credit_p=30000,
          n=3, top="Ramesh (₹500)", amounts="₹100, ₹200", why="x", similar="Ravi Teja", date="2026-11-20")


@pytest.mark.parametrize("key", KEYS)
def test_every_template_telugu_is_telugu_script(key):
    r = msg(key, "te", **KW)
    assert TE.search(r["text"]), (key, r["text"])
    assert not _words_outside(r["text"], {"Ramesh", "Sita", "Ravi", "Teja"}), (key, r["text"])
    assert r["text"] and r["lang"] == "te-IN"
    assert not re.search(r"[A-Za-z]", r["speech"]), (key, r["speech"])  # spoken form is pure Telugu (names transliterated)


@pytest.mark.parametrize("key", KEYS)
def test_every_template_hindi_is_devanagari(key):
    r = msg(key, "hi", **KW)
    assert HI.search(r["text"]), (key, r["text"])
    assert not _words_outside(r["text"], {"Ramesh", "Sita", "Ravi", "Teja"}), (key, r["text"])
    assert r["lang"] == "hi-IN" and not re.search(r"[A-Za-z]", r["speech"]), (key, r["speech"])


@pytest.mark.parametrize("key", KEYS)
def test_tanglish_and_hinglish_are_romanized_but_spoken_native(key):
    t = msg(key, "tanglish", **KW)
    h = msg(key, "hinglish", **KW)
    assert not TE.search(t["text"]) and not HI.search(h["text"])
    assert TE.search(t["speech"]) and t["lang"] == "te-IN"
    assert HI.search(h["speech"]) and h["lang"] == "hi-IN"


@pytest.mark.parametrize("key", KEYS)
def test_english_is_english(key):
    r = msg(key, "en", **KW)
    assert not TE.search(r["text"]) and not HI.search(r["text"]) and r["lang"] == "en-IN"


def test_names_are_spoken_in_target_script_but_shown_as_stored():
    r = msg("balance_owes", "te", name="Ramesh Kumar", bal_p=250000)
    assert "Ramesh Kumar" in r["text"] and "రమేష్ కుమార్" in r["speech"]
    r = msg("balance_owes", "hi", name="Sita Devi", bal_p=250000)
    assert "सीता देवी" in r["speech"]
    assert to_native("Ramesh", "te") == "రమేష్" and to_native("Venkat Rao", "hi") == "वेंकट राव"


def _interpret(c, text, language, **kw):
    r = c.post("/api/voice/interpret", json={"text": text, "language": language, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_full_flow_telugu_replies_end_to_end(authed):
    authed.post("/api/customers", json={"name": "Ramesh Kumar"})
    r = _interpret(authed, "రమేష్ కి 500 బాకీ రాయి", "te")
    assert r["status"] == "confirm" and r["intent"] == "add_credit"
    assert TE.search(r["reply"]["text"]) and "₹500" in r["reply"]["text"]
    assert r["reply"]["lang"] == "te-IN"
    done = authed.post("/api/voice/confirm", json={"pending_id": r["pending"]["id"]}).json()
    assert TE.search(done["reply"]["text"]) and "అయిపోయింది" in done["reply"]["text"]
    # payment received
    r2 = _interpret(authed, "రమేష్ దగ్గర 200 తీసుకో", "te")
    assert r2["intent"] == "add_payment" and TE.search(r2["reply"]["text"])
    # follow-up questions are Telugu too
    r3 = _interpret(authed, "రమేష్ 300 ఇచ్చాడు", "te", context=None)
    assert r3["status"] == "confirm"
    r4 = _interpret(authed, "300 జమ చేయి", "te")
    assert r4["status"] == "needs_info" and TE.search(r4["reply"]["text"])
    # unknown
    assert TE.search(_interpret(authed, "blah blah", "te")["reply"]["text"])
    # cancel returns a Telugu reply
    c = authed.post("/api/voice/cancel", json={"pending_id": r3["pending"]["id"]}).json()
    assert TE.search(c["reply"]["text"])
    # balance + summaries
    assert TE.search(_interpret(authed, "రమేష్ ఎంత బాకీ", "te")["reply"]["text"])
    for q in ["ఎవరెవరికి పైసలు ఇవ్వాలి", "ఎవరు ఎంత బాకీ ఉన్నారు", "మొత్తం బాకీ ఎంత", "పూర్తి లిస్ట్ చూపించు"]:
        o = _interpret(authed, q, "te")
        assert o["intent"] == "outstanding_report" and TE.search(o["reply"]["text"]), q
    t = _interpret(authed, "ఈరోజు లెక్క చూపించు", "te")
    assert t["intent"] == "today_transactions" and TE.search(t["reply"]["text"])


def test_full_flow_hindi_and_mixed_modes(authed):
    authed.post("/api/customers", json={"name": "Sita Devi"})
    r = _interpret(authed, "सीता ने 200 जमा किए", "hi")
    assert HI.search(r["reply"]["text"]) and r["reply"]["lang"] == "hi-IN"
    r = _interpret(authed, "Sita ne 200 jama kiye", "hinglish")
    assert not HI.search(r["reply"]["text"]) and HI.search(r["reply"]["speech"])
    r = _interpret(authed, "Sita 200 ichindi", "tanglish")
    assert not TE.search(r["reply"]["text"]) and TE.search(r["reply"]["speech"])
    r = _interpret(authed, "Sita paid 200", "en")
    assert "Record" in r["reply"]["text"] and r["reply"]["lang"] == "en-IN"


def test_overdue_warning_and_period_are_localized(authed):
    authed.post("/api/customers", json={"name": "Anita Sharma"})
    r = _interpret(authed, "Anita ne 900 diye yesterday", "hi")
    assert HI.search(r["reply"]["text"]) and "yesterday" not in r["reply"]["text"].lower() and "advance" not in r["reply"]["text"].lower().replace("एडवांस", "")
    o = _interpret(authed, "this month outstanding", "te")
    assert TE.search(o["reply"]["text"])


def test_invalid_language_rejected(authed):
    assert authed.post("/api/voice/interpret", json={"text": "x", "language": "fr"}).status_code == 422


# ── server speech fallback (/api/voice/tts) ──


def test_tts_requires_login(client):
    assert client.post("/api/voice/tts", json={"text": "హలో", "lang": "te-IN"}).status_code == 401


def test_tts_reports_unavailable_when_no_engine(authed, monkeypatch):
    monkeypatch.setenv("BOLTA_TTS", "off")
    assert authed.get("/api/capabilities").json()["tts"]["available"] is False
    r = authed.post("/api/voice/tts", json={"text": "హలో", "lang": "te-IN"})
    assert r.status_code == 501 and r.json()["error"]["code"] == "tts_unavailable"


def test_tts_returns_mp3_from_engine_and_validates(authed, monkeypatch):
    from app import tts

    calls = []
    monkeypatch.setattr(tts, "engines", lambda: ["edge"])
    monkeypatch.setitem(tts._ENGINE_FN, "edge", lambda text, lang, rate: calls.append((text, lang)) or b"ID3-fake-mp3")
    tts._cache.clear()
    r = authed.post("/api/voice/tts", json={"text": "అయిపోయింది! రమేష్ ఖాతాలో 500 రూపాయలు అప్పు రాశాను.", "lang": "te-IN", "rate": 1.0})
    assert r.status_code == 200 and r.headers["content-type"] == "audio/mpeg" and r.content == b"ID3-fake-mp3"
    assert r.headers["x-tts-engine"] == "edge" and calls[0][1] == "te-IN"
    authed.post("/api/voice/tts", json={"text": "అయిపోయింది! రమేష్ ఖాతాలో 500 రూపాయలు అప్పు రాశాను.", "lang": "te-IN", "rate": 1.0})
    assert len(calls) == 1  # second identical request is served from the cache
    assert authed.post("/api/voice/tts", json={"text": "x", "lang": "fr-FR"}).status_code == 422
    assert authed.post("/api/voice/tts", json={"text": "", "lang": "te-IN"}).status_code == 422
    assert authed.post("/api/voice/tts", json={"text": "x" * 501, "lang": "te-IN"}).status_code == 422


def test_tts_engine_failure_falls_through_then_reports(authed, monkeypatch):
    from app import tts

    monkeypatch.setattr(tts, "engines", lambda: ["edge", "gtts"])
    monkeypatch.setitem(tts._ENGINE_FN, "edge", lambda *a: (_ for _ in ()).throw(tts.TTSError("down")))
    monkeypatch.setitem(tts._ENGINE_FN, "gtts", lambda *a: b"ID3-gtts")
    tts._cache.clear()
    r = authed.post("/api/voice/tts", json={"text": "नमस्ते", "lang": "hi-IN"})
    assert r.status_code == 200 and r.headers["x-tts-engine"] == "gtts"
    monkeypatch.setitem(tts._ENGINE_FN, "gtts", lambda *a: (_ for _ in ()).throw(tts.TTSError("down")))
    tts._cache.clear()
    r = authed.post("/api/voice/tts", json={"text": "नमस्ते 2", "lang": "hi-IN"})
    assert r.status_code == 502 and r.json()["error"]["code"] == "tts_failed"


def test_tts_is_rate_limited_per_user(monkeypatch):
    from app import tts

    monkeypatch.setattr(tts, "engines", lambda: ["edge"])
    monkeypatch.setitem(tts._ENGINE_FN, "edge", lambda *a: b"x")
    tts._cache.clear(); tts._hits.clear()
    for i in range(40):
        tts.synthesize(99, f"t{i}", "te-IN")
    with pytest.raises(tts.TTSError):
        tts.synthesize(99, "one more", "te-IN")
