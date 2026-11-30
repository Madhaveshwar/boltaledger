import json, re, sys, urllib.request
import os; ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0,ROOT+'/backend'); BASE=os.environ.get('BASE_URL','http://localhost:8000')
src=open(''+ROOT+'/tests/backend/test_multilingual.py').read()
ns={}; exec(src[src.index("T=["):src.index("@pytest")], ns); T=ns['T']
src2=open(''+ROOT+'/tests/backend/test_natural_phrasings.py').read()
ns2={}; exec(src2[src2.index("N = ["):src2.index("@pytest")], ns2); T=T+ns2['N']   # 44 regression phrases + natural colloquial Telugu/Hindi/Tanglish phrasings
def reply_lang(t): return 'te' if re.search(r'[\u0C00-\u0C7F]',t) else 'hi' if re.search(r'[\u0900-\u097F]',t) else 'en'
def call(path, body, tok=None, method='POST'):
    req=urllib.request.Request(BASE+'/api'+path, data=json.dumps(body).encode() if body is not None else None, method=method, headers={'Content-Type':'application/json', **({'Authorization':'Bearer '+tok} if tok else {})})
    try: return json.load(urllib.request.urlopen(req))
    except urllib.error.HTTPError as e: return {'http':e.code, **json.load(e)}
tok=call('/auth/demo',None)['token']
cust={c['name']:c['id'] for c in json.load(urllib.request.urlopen(urllib.request.Request(BASE+'/api/customers',headers={'Authorization':'Bearer '+tok})))['items']}
want_status={'add_credit':'confirm','add_payment':'confirm','add_customer':'confirm'}
bad=0; confirmed=0
for text,intent,amt,cid in T:
    lang=reply_lang(text); r=call('/voice/interpret',{'text':text,'language':lang},tok)
    exp=want_status.get(intent,'answer')
    ok = r.get('status')==exp and r.get('intent') in (intent, intent) 
    if exp=='confirm' and ok and intent!='add_customer':
        s=r['pending']['summary']; ok = ok and abs(s['amount_paise']-int(float(amt)*100))<1 and s['type']==('credit' if intent=='add_credit' else 'payment')
    if ok and lang!='en' and not re.search(r'[\u0C00-\u0C7F\u0900-\u097F]', r['reply']['text']): ok=False  # reply must be in the selected script
    if not ok: bad+=1; print('FAIL',text,'->',r.get('status'),r.get('intent'),(r.get('pending') or {}).get('summary'))
    # cancel anything pending so nothing is saved by this run
    if r.get('pending'): call('/voice/cancel',{'pending_id':r['pending']['id']},tok)
print(f'{len(T)-bad}/{len(T)} phrases OK through /api/voice/interpret (all pending actions cancelled; nothing saved)')
# pick 3 phrases (one per script) and confirm through to the ledger
before={n:c for n,c in cust.items()}
def bal(n): return call('/customers?q='+n.split()[0],None,tok,'GET')['items'][0]['balance_paise']
for text,name,delta in [("రమేష్ కి 517 రూపాయలు అప్పు రాయి","Ramesh",51700),("सीता ने 211 रुपये जमा किए","Sita",-21100),("Ramesh ki 623 rupees udhaar add cheyyi","Ramesh",62300)]:
    b0=bal(name); r=call('/voice/interpret',{'text':text,'language':'te'},tok); c=call('/voice/confirm',{'pending_id':r['pending']['id']},tok); c2=call('/voice/confirm',{'pending_id':r['pending']['id']},tok); b1=bal(name)
    good = b1-b0==delta and c['status']=='done' and bool(c2.get('replayed')); bad += (not good)
    print('PASS' if b1-b0==delta and c['status']=='done' and c2.get('replayed') else 'FAIL', text,'delta',b1-b0,'replayed second confirm:',c2.get('replayed'))
if bad: sys.exit(1)
