"""Best-effort Roman -> Telugu / Devanagari transliteration of customer NAMES, used only for spoken replies.

Customer names are stored the way the shopkeeper typed them (usually Latin letters). A Telugu or Hindi
text-to-speech voice mispronounces Latin words in the middle of a Telugu/Hindi sentence, so for speech we
write the name in the target script. The shown text keeps the stored spelling. Approximate by design:
common names come from a small dictionary, everything else from simple sound rules.
"""
from __future__ import annotations

import re

_TE_CONS = {"k": "క", "kh": "ఖ", "g": "గ", "gh": "ఘ", "ch": "చ", "chh": "ఛ", "j": "జ", "jh": "ఝ", "t": "త", "th": "థ", "d": "ద", "dh": "ధ",
            "n": "న", "p": "ప", "ph": "ఫ", "f": "ఫ", "b": "బ", "bh": "భ", "m": "మ", "y": "య", "r": "ర", "l": "ల", "v": "వ", "w": "వ",
            "s": "స", "sh": "ష", "h": "హ", "z": "జ", "q": "క", "x": "క్స", "c": "క", "ksh": "క్ష", "ng": "ంగ"}
_TE_IND = {"a": "అ", "aa": "ఆ", "i": "ఇ", "ee": "ఈ", "u": "ఉ", "oo": "ఊ", "e": "ఎ", "ai": "ఐ", "o": "ఒ", "au": "ఔ"}
_TE_MAT = {"a": "", "aa": "ా", "i": "ి", "ee": "ీ", "u": "ు", "oo": "ూ", "e": "ె", "ai": "ై", "o": "ొ", "au": "ౌ"}
_HI_CONS = {"k": "क", "kh": "ख", "g": "ग", "gh": "घ", "ch": "च", "chh": "छ", "j": "ज", "jh": "झ", "t": "त", "th": "थ", "d": "द", "dh": "ध",
            "n": "न", "p": "प", "ph": "फ", "f": "फ", "b": "ब", "bh": "भ", "m": "म", "y": "य", "r": "र", "l": "ल", "v": "व", "w": "व",
            "s": "स", "sh": "श", "h": "ह", "z": "ज़", "q": "क", "x": "क्स", "c": "क", "ksh": "क्ष", "ng": "ंग"}
_HI_IND = {"a": "अ", "aa": "आ", "i": "इ", "ee": "ई", "u": "उ", "oo": "ऊ", "e": "ए", "ai": "ऐ", "o": "ओ", "au": "औ"}
_HI_MAT = {"a": "", "aa": "ा", "i": "ि", "ee": "ी", "u": "ु", "oo": "ू", "e": "े", "ai": "ै", "o": "ो", "au": "ौ"}

# common names / surnames (lowercase) -> (telugu, hindi)
_NAMES = {
    "ramesh": ("రమేష్", "रमेश"), "suresh": ("సురేష్", "सुरेश"), "mahesh": ("మహేష్", "महेश"), "ganesh": ("గణేష్", "गणेश"),
    "ravi": ("రవి", "रवि"), "sita": ("సీత", "सीता"), "anita": ("అనిత", "अनीता"), "venkat": ("వెంకట్", "वेंकट"),
    "venkatesh": ("వెంకటేష్", "वेंकटेश"), "kumar": ("కుమార్", "कुमार"), "devi": ("దేవి", "देवी"), "rao": ("రావు", "राव"),
    "sharma": ("శర్మ", "शर्मा"), "reddy": ("రెడ్డి", "रेड्डी"), "naidu": ("నాయుడు", "नायडू"), "singh": ("సింగ్", "सिंह"),
    "gupta": ("గుప్తా", "गुप्ता"), "lakshmi": ("లక్ష్మి", "लक्ष्मी"), "krishna": ("కృష్ణ", "कृष्णा"), "raju": ("రాజు", "राजू"),
    "kiran": ("కిరణ్", "किरण"), "mohan": ("మోహన్", "मोहन"), "teja": ("తేజ", "तेजा"), "sai": ("సాయి", "साई"), "rani": ("రాణి", "रानी"),
    "lal": ("లాల్", "लाल"), "prasad": ("ప్రసాద్", "प्रसाद"), "babu": ("బాబు", "बाबू"), "ram": ("రాం", "राम"), "shyam": ("శ్యామ్", "श्याम"),
    "ali": ("అలీ", "अली"), "khan": ("ఖాన్", "खान"), "ahmed": ("అహ్మద్", "अहमद"), "mohammed": ("మహమ్మద్", "मोहम्मद"),
    "priya": ("ప్రియ", "प्रिया"), "sunita": ("సునీత", "सुनीता"), "geeta": ("గీత", "गीता"), "radha": ("రాధ", "राधा"),
    "srinivas": ("శ్రీనివాస్", "श्रीनिवास"), "narayana": ("నారాయణ", "नारायण"), "swamy": ("స్వామి", "स्वामी"), "bhai": ("భాయ్", "भाई"),
    "amit": ("అమిత్", "अमित"), "rahul": ("రాహుల్", "राहुल"), "vijay": ("విజయ్", "विजय"), "ajay": ("అజయ్", "अजय"),
}

_CONS_TOK = ["ksh", "chh", "kh", "gh", "ch", "jh", "th", "dh", "ph", "bh", "sh", "ng"]
_VOW_TOK = ["aa", "ai", "au", "ee", "ii", "oo", "uu", "a", "e", "i", "o", "u"]
_VOW_NORM = {"ii": "ee", "uu": "oo"}


def _word(w: str, lang: str) -> str:
    low = w.lower()
    if low in _NAMES:
        return _NAMES[low][0 if lang == "te" else 1]
    cons, ind, mat, vir = (_TE_CONS, _TE_IND, _TE_MAT, "్") if lang == "te" else (_HI_CONS, _HI_IND, _HI_MAT, "्")
    i, n = 0, len(low)
    out: list[str] = []
    pend: list[str] = []  # consonants waiting for a vowel
    syll_vowels: list[tuple[int, str]] = []
    while i < n:
        for t in _VOW_TOK:
            if low.startswith(t, i):
                v = _VOW_NORM.get(t, t)
                last = i + len(t) >= n
                if v == "a" and last and lang == "hi" and len(low) > 2:
                    v = "aa"  # Hindi names end in long aa: Sita -> सीता
                if pend:
                    out.append(vir.join(cons[c] for c in pend) + mat[v])
                    pend = []
                else:
                    out.append(ind[v] if not out or out[-1] == " " else ind[v])
                i += len(t)
                break
        else:
            for t in _CONS_TOK + [c for c in "bcdfghjklmnpqrstvwxyz"]:
                if low.startswith(t, i):
                    pend.append(t if t in cons else t[0])
                    i += len(t)
                    break
            else:
                i += 1  # skip digits/punctuation inside the word
    if pend:
        tail = vir.join(cons[c] for c in pend)
        out.append(tail + (vir if lang == "te" else ""))
    return "".join(out)


def to_native(text: str, lang: str) -> str:
    """Transliterate every Latin word in `text` into Telugu ('te') or Devanagari ('hi'); other characters stay."""
    if lang not in ("te", "hi") or not text:
        return text
    return re.sub(r"[A-Za-z][A-Za-z']*", lambda m: _word(m.group(0).replace("'", ""), lang) or m.group(0), text)
