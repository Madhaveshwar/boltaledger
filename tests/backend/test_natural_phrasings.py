"""Natural, colloquial Telugu / Tanglish / Hindi / Hinglish / English phrasings that must work WITHOUT any LLM key."""
from decimal import Decimal

import pytest

from app.nlp.parser import parse

C = [{"id": 1, "name": "Ramesh Kumar"}, {"id": 2, "name": "Sita Devi"}, {"id": 3, "name": "Venkat Rao"}, {"id": 4, "name": "Anita Sharma"}]

# (text, intent, amount or None, customer id or None)
N = [
    # ── pending / receivables summaries ──
    ("నేను ఇంకా ఎవరెవరికి పైసలు ఇవ్వాలి", "outstanding_report", None, None),
    ("ఎవరెవరికి పైసలు ఇవ్వాలి", "outstanding_report", None, None),
    ("ఎవరు ఎంత బాకీ ఉన్నారు", "outstanding_report", None, None),
    ("ఎవరెవరు బాకీ ఉన్నారు", "outstanding_report", None, None),
    ("మొత్తం బాకీ ఎంత", "outstanding_report", None, None),
    ("పూర్తి లిస్ట్ చూపించు", "outstanding_report", None, None),
    ("పూర్తి లిస్టు చూపించు", "outstanding_report", None, None),
    ("pending list", "outstanding_report", None, None),
    ("full list", "outstanding_report", None, None),
    ("who owes me money", "outstanding_report", None, None),
    ("sabka baaki dikhao", "outstanding_report", None, None),
    ("kis kis ka baaki hai", "outstanding_report", None, None),
    ("पूरी लिस्ट दिखाओ", "outstanding_report", None, None),
    ("कुल बाकी कितना है", "outstanding_report", None, None),
    ("evarevaru baaki unnaru", "outstanding_report", None, None),
    ("motham baaki entha", "outstanding_report", None, None),
    # ── today ──
    ("ఈరోజు లెక్క చూపించు", "today_transactions", None, None),
    ("ఈ రోజు లెక్క చూపించు", "today_transactions", None, None),
    ("ivala lekka chupinchu", "today_transactions", None, None),
    ("आज का हिसाब दिखाओ", "today_transactions", None, None),
    ("aaj ka hisaab dikhao", "today_transactions", None, None),
    ("today's collections", "collected_today", None, None),
    ("ఈరోజు ఎంత వసూలైంది", "collected_today", None, None),
    ("ఈరోజు ఎంత వసూలు చేయాలి", "to_collect", None, None),
    # ── payment received ──
    ("రమేష్ దగ్గర 2500 తీసుకో", "add_payment", "2500", 1),
    ("రమేష్ దగ్గర 2500 తీసుకున్నాను", "add_payment", "2500", 1),
    ("రమేష్ దగ్గర 2500 రూపాయలు తీసుకున్నాను", "add_payment", "2500", 1),
    ("రమేష్ 2500 ఇచ్చాడు", "add_payment", "2500", 1),
    ("రమేష్ 2500 జమ చేయి", "add_payment", "2500", 1),
    ("రమేష్ 2500 కట్టాడు", "add_payment", "2500", 1),
    ("రమేష్ 2500 చెల్లించాడు", "add_payment", "2500", 1),
    ("Ramesh dagara 2500 teesuko", "add_payment", "2500", 1),
    ("Ramesh daggara 2500 tisukunnanu", "add_payment", "2500", 1),
    ("Ramesh 2500 ichadu", "add_payment", "2500", 1),
    ("Ramesh ne 2500 vasool diye", "add_payment", "2500", 1),
    ("Ramesh se 2500 vasool kiye", "add_payment", "2500", 1),
    ("Ramesh ne 2500 jama kiye", "add_payment", "2500", 1),
    ("रमेश से 2500 वसूल किए", "add_payment", "2500", 1),
    ("Ramesh 2500 received", "add_payment", "2500", 1),
    ("Ramesh gave 2500", "add_payment", "2500", 1),
    # ── credit given ──
    ("రమేష్ కి 500 బాకీ రాయి", "add_credit", "500", 1),
    ("రమేష్ కి 500 అప్పు ఇవ్వు", "add_credit", "500", 1),
    ("రమేష్ కి 500 ఉధార్ చేయి", "add_credit", "500", 1),
    ("రమేష్ కి 500 ఇచ్చాను", "add_credit", "500", 1),
    ("రమేష్ కి 500 ఇవ్వు", "add_credit", "500", 1),
    ("రమేష్ కి 500 రూపాయలు అప్పు", "add_credit", "500", 1),
    ("Ramesh ki 500 baaki rayi", "add_credit", "500", 1),
    ("Ramesh ki 500 appu ivvu", "add_credit", "500", 1),
    ("Ramesh ki 500 udhaar cheyyi", "add_credit", "500", 1),
    ("Ramesh ko 500 udhaar likho", "add_credit", "500", 1),
    ("Ramesh ko 500 udhaar de do", "add_credit", "500", 1),
    ("रमेश को 500 उधार दो", "add_credit", "500", 1),
    ("I gave Ramesh 500 on credit", "add_credit", "500", 1),
    # ── balance ──
    ("రమేష్ బ్యాలెన్స్ ఎంత", "get_balance", None, 1),
    ("రమేష్ ఎంత బాకీ", "get_balance", None, 1),
    ("రమేష్ ఎంత ఇవ్వాలి", "get_balance", None, 1),
    ("రమేష్ ఎంత బాకీ ఉన్నాడు", "get_balance", None, 1),
    ("Ramesh balance entha", "get_balance", None, 1),
    ("Ramesh ka kitna baaki hai", "get_balance", None, 1),
    ("रमेश का कितना बाकी है", "get_balance", None, 1),
    ("what is Ramesh's balance", "get_balance", None, 1),
    # ── history ──
    ("రమేష్ హిస్టరీ చూపించు", "get_history", None, 1),
    ("సీత లెక్క చూపించు", "get_history", None, 2),
    ("Ramesh ka hisaab dikhao", "get_history", None, 1),
    ("Sita history chupinchu", "get_history", None, 2),
    # ── add customer ──
    ("కొత్త కస్టమర్ రవి", "add_customer", None, None),
    ("కొత్త కస్టమర్ రవి యాడ్ చేయి", "add_customer", None, None),
    ("పేరు రవి యాడ్ చేయి", "add_customer", None, None),
    ("kotta customer Ravi add cheyyi", "add_customer", None, None),
    ("add customer Ravi", "add_customer", None, None),
    ("naya customer Ravi", "add_customer", None, None),
    ("नया कस्टमर रवि जोड़ो", "add_customer", None, None),
]


@pytest.mark.parametrize("text,intent,amount,cid", N)
def test_natural(text, intent, amount, cid):
    p = parse(text, C)
    assert p.intent == intent, (text, p.intent)
    if amount is not None:
        assert p.amount == Decimal(amount), (text, p.amount)
    if cid is not None:
        assert p.customer_resolved is not None and p.customer_resolved.id == cid, (text, p.customer_matches)


def test_add_customer_name_extracted():
    for t in ["కొత్త కస్టమర్ రవి యాడ్ చేయి", "పేరు రవి యాడ్ చేయి", "naya customer Ravi", "add customer Ravi"]:
        p = parse(t, C)
        assert p.name_guess and p.name_guess.replace(" ", "") in ("రవి", "Ravi"), (t, p.name_guess)
