"""Deterministic, multilingual intent parser (English, Hindi, Telugu and their mixes).

It is used (a) as the engine when no LLM key is configured, (b) as the fallback when the LLM
call fails, and (c) to double-check LLM output. It never guesses: ambiguous names/amounts are
returned as candidates so the caller can ask a follow-up question.

Vocabulary notes (documented for shopkeepers in the README):
  udhaar / udhar / appu / credit / liya / took   → credit given to the customer
  paid / payment / jama / chukaya / received / ichadu / kattadu → payment received
  baaki / balance / owe / entha / kitna          → asking for the outstanding balance
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from .numbers import CURRENCY, Found, find_amounts, tokenize
from .script import normalize_digits, phonetic_key, to_latin

# ───────────────────────────── vocabulary ─────────────────────────────

_PAY = """paid pay pays paying payment payments received receive receives returned return repaid repay settled settle cleared
clear deposit deposited deposits collected collect jama jamaa jama-kiya chukaya chukaye chuka chuke chukadiya wapas lautaya lauta
bhugtan mila mile mili milgaye ichadu ichchadu ichhadu icchadu ichindi ichchindi icchindi icharu ichcharu ichaaru ichhaaru
kattadu kattaru kattindi kattesadu kattesaru chellinchadu chellinchaaru chellincharu chellinchindi tirigi tirigiichadu
vachindi vachayi vacchindi vachhindi jamachesadu jamachesaru jamachesindi
जमा चुकाया चुकाए वापस मिला मिले भुगतान ఇచ్చాడు ఇచ్చారు ఇచ్చింది కట్టాడు కట్టారు కట్టింది చెల్లించాడు చెల్లించారు తిరిగి జమ
vasool vasooli wasool vasul vasoolu वसूल वसूली వసూలు వసూల్ వసూలైంది
teesuko tisuko teesukoo teesukunnanu teesukunnaanu tisukunnanu tesukunnanu tiskunnanu teesukunna tisukunna teesukonnanu
తీసుకో తీసుకున్నాను తీసుకున్నా తీసుకొన్నాను తీసుకొని కట్టాను జమచేయి kattanu kattaanu jamacheyyi jamacheyi జమచేశాను చెల్లించాను""".split()

_CREDIT = """udhaar udhar udhari uddhar udhaari credit credited borrowed borrow borrows loan appu appulu appuga liya liye liyaa liye-hain
took taken take tisukunnadu teesukunnadu teesukunnaru tisukunnaru tesukunnadu tesukunnaru gave given give giving
उधार उधारी लिया लिए అప్పు అప్పుగా తీసుకున్నాడు తీసుకున్నారు క్రెడిట్ क्रेडिट ఉధార్ ఉద్దార్ ఉధారి उधारी बाकी-लिखो""".split()

# first-person "put it on the tab" verbs — support a credit reading
_ENTRY = """add added adding lo likho likh likhdo likhlo likh-do dalo jodo jod rakho cheyyi cheyyandi cheyyala cheyyali cheyyu chey
enter record note karo kardo kar ivvu ivvandi ivvali raayi rayi rayandi vrayi ఆడ్ యాడ్ చేయి చేయండి చేయాలా""".split()

_BALANCE = """balance bal owe owes owed owing outstanding pending due dues baaki baki baakee bakaya bakaaya baaqi kitna kitni kitne
entha enta entho ento how-much total hisab hisaab lekka lekkalu undi unnayi
बाकी बकाया कितना कितने हिसाब ఎంత బాకీ బ్యాలెన్స్ లెక్క ఉంది""".split()

_HISTORY = """history transactions transaction txn txns statement khata khaata ledger entries lenden len-den details detail list
lekkalu charitra పాత చరిత్ర లావాదేవీలు खाता लेनदेन इतिहास""".split()

_TODAY = """today todays today's aaj aj ivala ivvala eeroju ee-roju iroju roju rooju आज ఇవాళ ఈరోజు ఇవ్వాళ రోజు""".split()
_YESTERDAY = """yesterday ninna ninne kal-beeta बीता-कल నిన్న""".split()
_MONTH = """month monthly mahina mahine mahine-me nela nelalo nelaku maas महीना महीने నెల""".split()
_WEEK = """week weekly hafta hafte vaaram varam saptah हफ्ता सप्ताह వారం""".split()

_COLLECT = """collect collected collection collections vasool vasoolu wasool vasool-hua jama-hua vasulu వసూలు వసూళ్లు वसूल వచ్చింది వసూలైంది వసూలైనది వసూల్ vasoolaindi vasoolaindhi vasulaindi""".split()
_SHOULD = """should need needs must ought supposed karna-hai karni-hai chahiye ravali raavali ravalsina avvali vasool-karna
लेना-है करना-है चाहिए రావాలి చేయాలి చేయాలా-వసూలు వసూలుచేయాలి cheyali cheyyali-vasool""".split()
_OUTSTANDING_WORDS = """outstanding pending unpaid dues due overdue baaki baki bakaya unpaid owing owe owes""".split()
_REPORT = """report reports summary overview list who everyone everybody all sabka sabhi sabko sab andariki andaru kiskis
evarevariki evarevaru evarevarikee ఎవరెవరికి ఎవరెవరు ఎవరు ఎవరికి అందరి అందరికి అందరు
motham mottam mottan total full complete entire overall poori poora pura puri poorti purti పూర్తి మొత్తం కుల kul कुल पूरी पूरा सबका सबके सभी सब किस""".split()
_SALES = """sales sale sold sell becha bechna ammakam ammakalu బిక్రీ""".split()

_CUSTOMER_WORD = """customer customers grahak grahakudu client party kasturi viniyogadaru కస్టమర్ ग्राहक कस्टमर""".split()
_ADD_WORD = """add new create register naya naye nayi kotta kothha jodo jod kotha register-karo add-cheyyi యాడ్ కొత్త नया नई नए जोड़ो""".split()
_NAME_WORD = """named called name naam peru pere పేరు नाम""".split()

_QUESTION = """how what which who kitna kitni kitne kya kaun entha enta emiti evaru ela ఎంత ఏమిటి कितना कितने क्या कौन""".split()

_FILLER = """a an the to for of on in at from by with and or is are was were am be been do does did me my mine our i we you your
please pls show tell give get see check what how much many ka ki ke ko ne se me mein par pe hai hain hain tha thi hua hui hue
aur mera meri mere humara hamara ye yeh wo woh is us isko usko liye lie liye
ki ku ni lo lone ni ga gaa nundi nunchi tho tho vaadu vadu undhi undi ledu kaadu naku naaku nenu na naa mee mi
bhai bhaiya bhaiyya bhabhi didi anna annaya akka garu gaaru ji saab sahab sahib uncle aunty auntie madam sir sri shri smt mr mrs ms
amma nanna babu babai thammudu
rupees rupee rs inr rupaye rupaya rupayalu rupayi rupai rupay rupeeslu rupayala
amount cash upi account acct khate khaate khatha khathalo akaunt
this last next current ye yeh ee aa
ఆ ఈ కి కు ని లో తో నుండి గారు అన్న అక్క బాబు దగ్గర daggara dagara dhaggara dhagara daggaraunchi
chupinchu choopinchu chupinchandi chupinchu చూపించు చూపించండి dikhao dikha dikhaiye dikhana दिखाओ दिखाइए बताओ batao cheppu cheppandi చెప్పు చెప్పండి
nenu inka ఇంకా నేను పైసలు paisalu paisa పైసా డబ్బులు dabbulu dabbu daboo ivvali ivvaali ఇవ్వాలి
unnaru unnaaru unnadu unnadhi ఉన్నారు ఉన్నాడు ఉన్నది kitna kitni hai हैं है
का की के को ने से में पर है हैं था थी भाई जी साहब
rupayalu రూపాయలు रुपये रुपया""".split()

_NON_NAME_EXTRA = set(_PAY + _CREDIT + _ENTRY + _BALANCE + _HISTORY + _TODAY + _YESTERDAY + _MONTH + _WEEK + _COLLECT + _SHOULD
                      + _OUTSTANDING_WORDS + _REPORT + _SALES + _CUSTOMER_WORD + _ADD_WORD + _NAME_WORD + _QUESTION + _FILLER)


def _vocab(words: list[str]) -> tuple[set[str], set[str]]:
    exact = {to_latin(w).lower() for w in words} | {w.lower() for w in words}
    keys = {k for k in (phonetic_key(w) for w in words) if len(k) >= 3}
    return exact, keys


_V = {name: _vocab(words) for name, words in {
    "pay": _PAY, "credit": _CREDIT, "entry": _ENTRY, "balance": _BALANCE, "history": _HISTORY, "today": _TODAY,
    "yesterday": _YESTERDAY, "month": _MONTH, "week": _WEEK, "collect": _COLLECT, "should": _SHOULD,
    "outstanding": _OUTSTANDING_WORDS, "report": _REPORT, "sales": _SALES, "customer": _CUSTOMER_WORD,
    "add": _ADD_WORD, "name": _NAME_WORD, "question": _QUESTION, "reserved": list(_NON_NAME_EXTRA),
}.items()}

# Short or common words that the phonetic key would match too loosely: require an exact match.
_EXACT_ONLY = {"pay", "entry", "customer", "name", "add", "question", "reserved", "should", "report", "today", "week", "month"}


def _is(cat: str, tok: str) -> bool:
    exact, keys = _V[cat]
    if tok in exact:
        return True
    if cat in _EXACT_ONLY:
        return False
    k = phonetic_key(tok)
    return len(k) >= 3 and k in keys


def _any(cat: str, toks: list[str]) -> bool:
    return any(_is(cat, t) for t in toks)


# ───────────────────────────── data classes ─────────────────────────────


@dataclass
class CustomerMatch:
    id: int
    name: str
    score: float


@dataclass
class Parsed:
    intent: str = "unknown"
    # transaction/slot data
    customer_matches: list[CustomerMatch] = field(default_factory=list)
    name_guess: str | None = None
    amount: Decimal | None = None
    amount_candidates: list[Decimal] = field(default_factory=list)
    txn_type: str | None = None  # credit | payment | None (unclear)
    description: str = ""
    date_hint: str | None = None  # 'today' | 'yesterday' | 'YYYY-MM-DD'
    period: str | None = None  # today | week | month
    provider: str = "rules"
    notes: list[str] = field(default_factory=list)

    @property
    def customer_resolved(self) -> CustomerMatch | None:
        if not self.customer_matches:
            return None
        top = self.customer_matches[0]
        rivals = [m for m in self.customer_matches[1:] if top.score - m.score < 0.06]
        return None if rivals else top

    @property
    def ambiguous_customers(self) -> list[CustomerMatch]:
        if len(self.customer_matches) < 2:
            return []
        top = self.customer_matches[0]
        return [m for m in self.customer_matches if top.score - m.score < 0.06] if top.score - self.customer_matches[1].score < 0.06 else []


# ───────────────────────────── helpers ─────────────────────────────


@dataclass
class Tok:
    orig: str
    norm: str  # transliterated, lowercased
    key: str


def _tokens(text: str) -> list[Tok]:
    text = normalize_digits(text)
    out = []
    for raw in re.split(r"\s+", text.strip()):
        orig = raw.strip(".,?!;:\"()[]{}।|")
        if not orig:
            continue
        orig = orig.strip("'")
        norm = to_latin(orig).lower().replace("'s", "").replace("’s", "")
        norm = re.sub(r"[^a-z0-9₹.\-]", "", norm)
        out.append(Tok(orig=orig, norm=norm, key=phonetic_key(orig)))
    return out


def detect_type(norms: list[str]) -> str | None:
    """'payment' / 'credit' / None if the sentence doesn't say."""
    pay = _any("pay", norms)
    cred = _any("credit", norms)
    # "Venkat gave 2000" (he gave me) is a payment; "I gave Venkat 2000" / "gave 2000 to Venkat" is credit.
    if "gave" in norms and not pay:
        return "credit" if any(n in {"i", "to", "ko", "ki"} for n in norms) else "payment"
    # "Ramesh ka 500 baaki likho" (write 500 as pending against Ramesh) is credit.
    if not pay and not cred and any(n in {"baaki", "baki", "baakee", "बाकी"} for n in norms) and _any("entry", norms):
        return "credit"
    if pay:
        # "udhaar chukaya" (cleared the udhaar) is a payment; so is "paid back credit"
        took = any(n in {"liya", "liye", "took", "taken", "borrowed", "tisukunnadu", "teesukunnadu"} for n in norms)
        return "credit" if (took and not _strong_pay(norms)) else "payment"
    if cred:
        return "credit"
    # Hindi: "Ramesh ne 200 diye" (he gave → payment) vs "Ramesh ko 200 diye" (I gave → credit)
    gave = any(n in {"diya", "diye", "die", "diyaa", "dia", "de", "dena", "deta"} for n in norms)
    if gave:
        if "ne" in norms:
            return "payment"
        if "ko" in norms or "ki" in norms:
            return "credit"
    if any(n in {"icchanu", "ichanu", "ichhanu", "ichaanu", "ichchanu", "ichchaanu", "icchaanu", "ichhaanu"} for n in norms):
        return "credit"
    # Telugu "Ramesh ki 500 ivvu" (give 500 to Ramesh) is credit given
    if any(n in {"ivvu", "ivvandi", "ivvaali", "ivvali", "ivvaru", "icchevu"} for n in norms) and any(n in {"ki", "ku", "kii"} for n in norms):
        return "credit"
    return None


def _strong_pay(norms: list[str]) -> bool:
    return any(n in {"paid", "payment", "received", "returned", "repaid", "chukaya", "chukaye", "wapas", "jama", "kattadu", "kattaru", "ichadu", "ichindi", "icharu"} for n in norms)


def resolve_customers(tokens: list[Tok], customers: list[dict]) -> list[CustomerMatch]:
    """Score each known customer against the words that were spoken."""
    if not customers:
        return []
    # words that are clearly vocabulary shouldn't be matched against names unless they ARE the name
    cand_tokens = [t for t in tokens if t.norm and not re.fullmatch(r"[\d.,₹\-]+", t.norm)]
    matches: list[CustomerMatch] = []
    for c in customers:
        parts = [p for p in re.split(r"\s+", c["name"].strip()) if p]
        part_norms = [to_latin(p).lower() for p in parts]
        part_keys = [phonetic_key(p) for p in parts]
        hits = []
        for pn, pk in zip(part_norms, part_keys):
            best = 0.0
            for t in cand_tokens:
                if t.norm == pn:
                    best = max(best, 1.0)
                elif len(pk) >= 2 and t.key == pk and not (_is("reserved", t.norm) and t.norm != pn):
                    best = max(best, 0.92)
                elif len(pk) >= 3 and len(t.key) >= 3 and _ratio(t.key, pk) >= 0.85 and not _is("reserved", t.norm):
                    best = max(best, 0.8)
            hits.append(best)
        if not hits or max(hits) == 0:
            continue
        coverage = sum(1 for h in hits if h >= 0.8) / len(hits)
        strength = max(hits)
        score = strength * (0.55 + 0.45 * coverage) if len(hits) > 1 else strength
        matches.append(CustomerMatch(id=c["id"], name=c["name"], score=round(score, 3)))
    matches.sort(key=lambda m: (-m.score, m.name.lower()))
    # drop weak matches when a strong one exists
    if matches and matches[0].score >= 0.9:
        matches = [m for m in matches if m.score >= 0.5]
    return matches


def _ratio(a: str, b: str) -> float:
    from difflib import SequenceMatcher

    return SequenceMatcher(None, a, b).ratio()


def _name_guess(tokens: list[Tok], used: set[int]) -> str | None:
    """Leftover words that look like a name: not vocabulary, not numbers, not currency."""
    keep: list[Tok] = []
    for i, t in enumerate(tokens):
        if i in used or not t.norm:
            continue
        if re.fullmatch(r"[\d.,₹\-]+", t.norm) or t.norm in CURRENCY or t.orig in CURRENCY:
            continue
        if _is("reserved", t.norm) or t.norm in _NON_NAME_EXTRA or t.orig in _NON_NAME_EXTRA:
            continue
        if any(_is(c, t.norm) for c in ("pay", "credit", "balance", "history", "collect", "outstanding", "customer", "add", "name")):
            continue
        if len(t.norm) < 2:
            continue
        if find_amounts(t.orig):
            continue
        keep.append(t)
    if not keep:
        return None
    # take the first run of adjacent leftover tokens (max 3 words)
    first_idx = tokens.index(keep[0])
    run = [keep[0]]
    for t in keep[1:]:
        if tokens.index(t) == tokens.index(run[-1]) + 1 and len(run) < 3:
            run.append(t)
        else:
            break
    name = " ".join(t.orig for t in run)
    if name.isascii():
        name = " ".join(w[:1].upper() + w[1:] if w.islower() else w for w in name.split())
    return name


def _date_hint(text: str, norms: list[str]) -> str | None:
    m = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b", text)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
        try:
            yy = date.today().year if not y else (int(y) + 2000 if len(y) == 2 else int(y))
            return date(yy, mo, d).isoformat()
        except ValueError:
            return None
    if _any("yesterday", norms):
        return "yesterday"
    if _any("today", norms):
        return "today"
    return None


def _description(text: str) -> str:
    m = re.search(r"\bfor\s+([A-Za-z][A-Za-z &]{2,40}?)(?=$|[.,?!]|\s+(?:to|from|on|today|yesterday)\b|\s+\d)", text, re.I)
    if m:
        d = m.group(1).strip()
        if d.lower() not in {"me", "him", "her", "them", "it", "today", "yesterday", "now"} and not _is("reserved", d.lower()):
            return d[:60]
    return ""


# ───────────────────────────── main entry points ─────────────────────────────


def parse(text: str, customers: list[dict] | None = None) -> Parsed:
    customers = customers or []
    text = (text or "").strip()
    p = Parsed()
    toks = _tokens(text)
    norms = [t.norm for t in toks]

    amounts = find_amounts(text)
    _pick_amount(p, amounts)
    p.date_hint = _date_hint(text, norms)
    p.description = _description(text)
    if _any("month", norms):
        p.period = "month"
    elif _any("week", norms):
        p.period = "week"
    elif _any("today", norms):
        p.period = "today"

    p.customer_matches = resolve_customers(toks, customers)
    used = _used_indexes(toks, p, amounts, customers)

    has_cust_word = _any("customer", norms)
    has_add = _any("add", norms) or _any("entry", norms)
    has_amount = p.amount is not None or bool(p.amount_candidates)
    p.txn_type = detect_type(norms)
    wants_balance = _any("balance", norms)
    wants_history = _any("history", norms)
    wants_collect = _any("collect", norms)
    wants_should = _any("should", norms)
    has_customer = bool(p.customer_matches)

    # 1) add a customer ("kotta customer Ravi", "పేరు రవి యాడ్ చేయి" - name marker + add verb, no amount)
    if (has_cust_word and (has_add or _any("name", norms)) and not has_amount) or (
        not has_amount and _any("name", norms) and _any("add", norms)
    ):
        p.intent = "add_customer"
        p.name_guess = _name_after_marker(toks) or _name_guess(toks, used)
        return p

    # 2) transaction (an amount plus something that says what to do with it)
    if has_amount and (p.txn_type or has_customer or p.name_guess or _name_guess(toks, used)):
        if not has_customer:
            p.name_guess = _name_guess(toks, used)
        if p.txn_type == "payment":
            p.intent = "add_payment"
        elif p.txn_type == "credit":
            p.intent = "add_credit"
        else:
            p.intent = "transaction_unclear"
        return p

    # 3) questions about "today" / reports
    #    "ఈరోజు లెక్క చూపించు" / "aaj ka hisaab dikhao" = today's account (no customer named)
    if not has_customer and not has_amount and not wants_collect and _any("today", norms) and any(
        n in {"lekka", "lekkalu", "lekkha", "hisaab", "hisab", "hisabu", "hisabh", "khata", "khaata", "लेखा", "हिसाब"} or n.startswith(("lek", "hisa"))
        for n in norms
    ):
        p.intent = "today_transactions"
        return p
    if wants_history and (_any("today", norms) or not has_customer) and not has_customer:
        p.intent = "today_transactions" if _any("today", norms) or "transactions" in norms else "outstanding_report"
        return p
    if wants_collect and not has_customer:
        p.intent = "to_collect" if wants_should or _any("outstanding", norms) else "collected_today"
        if p.period is None:
            p.period = "today"
        return p
    if _any("sales", norms) and not has_customer:
        p.intent = "collected_today"
        p.notes.append("sales")
        return p
    if _any("outstanding", norms) and not has_customer and not _any("question", norms) or (
        not has_customer and any(n in {"who", "kis", "kaun", "evaru"} for n in norms) and (_any("balance", norms) or _any("outstanding", norms))
    ):
        p.intent = "outstanding_report"
        return p
    if _any("report", norms) and not has_customer:
        p.intent = "outstanding_report"
        return p
    if _any("history", norms) and _any("today", norms):
        p.intent = "today_transactions"
        return p

    # 3b) "Ramesh paid" / "Sita ko udhaar" with no amount: a transaction whose amount is still missing.
    #     The planner will ask "how much?" rather than guess. Questions fall through to step 4.
    is_question = wants_balance or wants_history or "?" in text or bool(re.search(r"\b(how much|kitna|kitne|entha|enta|owe|owes|baaki|baki)\b", text.lower()))
    if not has_amount and has_customer and p.txn_type in ("payment", "credit") and not is_question:
        p.intent = "add_payment" if p.txn_type == "payment" else "add_credit"
        return p

    # 4) per-customer questions
    guess = None if has_customer else _name_guess(toks, used)
    low = text.lower()
    if wants_balance and re.search(r"\b(dikhao|dikha|dikhana|dikhaiye|show|chupinchu|chupinchandi)\b|दिखाओ|చూపించు", low) and re.search(r"hisab|hisaab|lekka|हिसाब|లెక్క", low):
        wants_history = True  # "Sita ka hisaab dikhao" = show her statement, not just the total
    if has_customer or (guess and (wants_balance or wants_history)):
        p.name_guess = guess
        p.intent = "get_history" if wants_history else "get_balance"
        return p
    p.intent = "unknown"
    return p


def _pick_amount(p: Parsed, found: list[Found]) -> None:
    if not found:
        return
    plausible = [f for f in found if f.value > 0]
    # Hindi "do"/"दो" is also the verb "give" ("500 udhaar do"): a lone one is not an amount when another amount exists.
    if len(plausible) > 1:
        plausible = [f for f in plausible if f.text.strip().lower() not in {"do", "दो"}] or plausible
    near = [f for f in plausible if f.near_currency]
    pool = near if near else plausible
    distinct = []
    for f in pool:
        if f.value not in distinct:
            distinct.append(f.value)
    if len(distinct) == 1:
        p.amount = distinct[0]
    elif len(distinct) > 1:
        p.amount_candidates = distinct


def _used_indexes(toks: list[Tok], p: Parsed, amounts: list[Found], customers: list[dict]) -> set[int]:
    used: set[int] = set()
    # tokens that matched a known customer
    for m in p.customer_matches[:3]:
        parts = [to_latin(x).lower() for x in m.name.split()]
        pkeys = [phonetic_key(x) for x in m.name.split()]
        for i, t in enumerate(toks):
            if t.norm in parts or (t.key and t.key in pkeys):
                used.add(i)
    return used


def _name_after_marker(toks: list[Tok]) -> str | None:
    for i, t in enumerate(toks):
        if _is("name", t.norm) or _is("customer", t.norm):
            rest = [x for x in toks[i + 1 :] if not _is("reserved", x.norm) and x.norm]
            if rest:
                run = rest[:3]
                name = " ".join(x.orig for x in run)
                if name.isascii():
                    name = " ".join(w[:1].upper() + w[1:] if w.islower() else w for w in name.split())
                return name
    return None


# ── follow-up answers to a clarifying question ──


def parse_slot(slot: str, text: str, customers: list[dict], choices: list[dict] | None = None) -> Parsed:
    """Interpret a short reply ("Ramesh", "500", "udhaar") to a question we just asked."""
    p = Parsed(intent="slot")
    toks = _tokens(text)
    norms = [t.norm for t in toks]
    if slot == "amount":
        _pick_amount(p, find_amounts(text))
    elif slot == "customer":
        pool = choices if choices else customers
        p.customer_matches = resolve_customers(toks, pool)
        if not p.customer_matches:
            p.name_guess = _name_guess(toks, set())
    elif slot == "type":
        p.txn_type = detect_type(norms)
        if p.txn_type is None:
            if any(n in {"credit", "udhaar", "udhar", "appu"} for n in norms):
                p.txn_type = "credit"
            elif any(n in {"payment", "paid", "jama", "received"} for n in norms):
                p.txn_type = "payment"
    elif slot == "yes_no":
        if any(n in {"yes", "y", "ok", "okay", "haan", "ha", "han", "avunu", "sare", "confirm", "sure", "theek", "thik"} for n in norms) or any(
            t.orig in {"हाँ", "हां", "అవును", "సరే"} for t in toks
        ):
            p.notes.append("yes")
        elif any(n in {"no", "nahi", "nahin", "kadu", "vaddu", "cancel", "stop"} for n in norms) or any(
            t.orig in {"नहीं", "కాదు", "వద్దు"} for t in toks
        ):
            p.notes.append("no")
    return p


def resolve_date(hint: str | None, today: date) -> str | None:
    if not hint:
        return None
    if hint == "today":
        return today.isoformat()
    if hint == "yesterday":
        return (today - timedelta(days=1)).isoformat()
    return hint
