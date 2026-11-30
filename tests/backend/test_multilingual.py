"""Regression battery: English, Hindi, Telugu, Hinglish and Tanglish phrasings must parse to the right intent, amount and customer."""
from decimal import Decimal

import pytest

from app.nlp.parser import parse

C = [{"id": 1, "name": "Ramesh Kumar"}, {"id": 2, "name": "Sita Devi"}, {"id": 3, "name": "Venkat Rao"}, {"id": 4, "name": "Anita Sharma"}]
T=[
("Add 500 rupees credit to Ramesh","add_credit","500",1),
("Ramesh ko 500 rupaye udhaar do","add_credit","500",1),
("Ramesh ki 500 rupees udhaar lo","add_credit","500",1),
("Ramesh ka 500 baaki likho","add_credit","500",1),
("Ramesh ne 300 diye","add_payment","300",1),
("Ramesh ne teen sau rupaye diye","add_payment","300",1),
("Sita ne paanch sau rupaye jama kiye","add_payment","500",2),
("Sita paid 200 rupees","add_payment","200",2),
("Sita 200 rupees ichindi","add_payment","200",2),
("Sita 200 rupees icharu","add_payment","200",2),
("Venkat 1500 rupees chellinchadu","add_payment","1500",3),
("Ramesh ki 500 rupees udhaar add cheyyi","add_credit","500",1),
("Ramesh account lo 500 credit add cheyyi","add_credit","500",1),
("Ramesh ki 500 appu rayi","add_credit","500",1),
("Anita ki ek hazaar udhaar","add_credit","1000",4),
("Anita ko dhai sau udhaar","add_credit","250",4),
("Anita ko dedh sau udhaar","add_credit","150",4),
("Anita paid five hundred rupees","add_payment","500",4),
("Anita paid 1,250 rupees","add_payment","1250",4),
("Anita paid rs 99.50","add_payment","99.50",4),
("Anita paid ₹300","add_payment","300",4),
("Venkat gave two thousand","add_payment","2000",3),
("రమేష్ కి 500 రూపాయలు అప్పు రాయి","add_credit","500",1),
("సీత 200 రూపాయలు ఇచ్చింది","add_payment","200",2),
("సీత ఇచ్చింది ఐదు వందలు","add_payment","500",2),
("వెంకట్ కి వెయ్యి రూపాయలు అప్పు","add_credit","1000",3),
("रमेश की 500 रुपये उधार लिखो","add_credit","500",1),
("सीता ने 200 रुपये दिए","add_payment","200",2),
("सीता ने दो सौ रुपये जमा किए","add_payment","200",2),
("वेंकट को एक हजार उधार","add_credit","1000",3),
("Ramesh total balance entha?","get_balance",None,1),
("Ramesh ka baaki kitna hai","get_balance",None,1),
("रमेश का बाकी कितना है","get_balance",None,1),
("రమేష్ బాకీ ఎంత","get_balance",None,1),
("How much does Ramesh owe?","get_balance",None,1),
("Show Sita's transaction history","get_history",None,2),
("Sita ka hisaab dikhao","get_history",None,2),
("Show today's transactions","today_transactions",None,None),
("How much did I collect today?","collected_today",None,None),
("How much money should I collect today?","to_collect",None,None),
("aaj kitna collect hua","collected_today",None,None),
("Show this month's outstanding payments","outstanding_report",None,None),
("Add a new customer named Ravi","add_customer",None,None),
("naya customer Ravi add karo","add_customer",None,None),
]


@pytest.mark.parametrize("text,intent,amount,cid", T)
def test_phrase(text, intent, amount, cid):
    p = parse(text, C)
    assert p.intent == intent
    if amount is not None:
        assert p.amount == Decimal(amount)
    if cid is not None:
        assert p.customer_resolved is not None and p.customer_resolved.id == cid
