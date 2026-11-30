import sys
import sys; import os; ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0,ROOT+'/backend'); BASE=os.environ.get('BASE_URL','http://localhost:8000')
from app.nlp.parser import parse
C=[{"id":1,"name":"Ramesh Kumar"},{"id":2,"name":"Sita Devi"},{"id":3,"name":"Venkat Rao"},{"id":4,"name":"Anita Sharma"}]
# (text, intent, amount(paise-rupees str or None), customer id or None)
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
bad=0
for t,i,a,c in T:
    p=parse(t,C); got=(p.intent, str(p.amount) if p.amount is not None else None, p.customer_resolved.id if p.customer_resolved else None)
    from decimal import Decimal
    ok = got[0]==i and (a is None or (got[1] is not None and Decimal(got[1])==Decimal(a))) and (c is None or got[2]==c)
    if not ok: bad+=1; print("FAIL",t,"->",got,"expected",(i,a,c))
print(len(T)-bad,"/",len(T),"ok")
