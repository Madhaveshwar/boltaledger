"""Find rupee amounts in free text: digits ("1,250", "5k", "2.5 lakh") and number words in
English, Hindi and Telugu (romanized or native script).

`find_amounts` returns every number it finds, flagged by whether a currency word sits next to
it, so the caller can refuse to guess when the sentence is ambiguous.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from .script import normalize_digits

D = Decimal

CURRENCY = {
    "₹", "rs", "inr", "rupee", "rupees", "rupaye", "rupaya", "rupay", "rupayalu", "rupayi", "rupai", "rupayaal",
    "rupeeslu", "rupayala", "rupayalaku", "rupayalu",
    "रुपये", "रुपया", "रुपए", "रूपये", "रु", "రూపాయలు", "రూపాయి", "రూపాయల", "రూ",
}

_UNITS: dict[str, Decimal] = {}


def _add(value: int | float, *words: str) -> None:
    for w in words:
        _UNITS[w] = D(str(value))


# English
for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen".split()
):
    _add(i, w)
for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2):
    _add(i * 10, w)

# Hindi (romanized) — 1-20 and tens, plus the very common in-between values
for v, ws in {
    1: ("ek", "ik"), 2: ("do",), 3: ("teen", "tin"), 4: ("char", "chaar"), 5: ("paanch", "panch", "paach", "pach"),
    6: ("chhe", "che", "chhah", "chah", "chhai"), 7: ("saat", "sat"), 8: ("aath", "ath"), 9: ("nau", "nao"),
    10: ("das", "dus"), 11: ("gyarah", "gyaarah", "igyarah"), 12: ("barah", "baarah"), 13: ("terah", "tera"),
    14: ("chaudah", "chaudaha"), 15: ("pandrah", "pandra"), 16: ("solah", "sola"), 17: ("satrah", "satra"),
    18: ("atharah", "athaarah", "athara"), 19: ("unnis", "unees", "unis"), 20: ("bees", "bis", "bees"),
    25: ("pachchis", "pachis", "pacchis", "paccis"), 30: ("tees", "tis"), 35: ("paintis", "paitis"),
    40: ("chalis", "chaalis", "chalees"), 45: ("paintalis", "paintaalis"), 50: ("pachas", "pachaas", "pachaash", "pachash"),
    60: ("saath", "saठ", "sath"), 70: ("sattar", "sattari", "satar"), 75: ("pachhattar", "pachattar", "pichattar"),
    80: ("assi", "asi"), 90: ("nabbe", "nabbay", "nabbe"), 15.0: ("pandrah",),
}.items():
    _add(v, *ws)
_add(21, "ikkis", "ikkees"); _add(22, "baais", "bais"); _add(24, "chaubis", "chaubees"); _add(26, "chhabbis")
_add(28, "attaais", "atthais"); _add(33, "taintis"); _add(36, "chhattis"); _add(55, "pachpan", "pachpun")
_add(99, "ninyanve", "ninyanbe")

# Telugu (romanized)
for v, ws in {
    1: ("okati", "okka"), 2: ("rendu", "randu"), 3: ("moodu", "mudu", "mooda"), 4: ("nalugu", "naalugu"),
    5: ("aidu", "ayidu", "ainthu", "aindu"), 6: ("aaru", "aru"), 7: ("edu", "eadu"), 8: ("enimidi", "enimidhi", "enmidi"),
    9: ("tommidi", "tommidhi", "thommidi"), 10: ("padi", "padhi"), 11: ("padakondu", "pandommidi"), 12: ("pannendu", "panenndu"),
    15: ("padihenu", "padihenu"), 20: ("iravai", "iruvai", "iravy"), 25: ("iravai-aidu", "iravaiaidu"),
    30: ("muppai", "muppy"), 40: ("nalabhai", "nalubhai", "nalabai"), 50: ("yabhai", "yabai", "yaabhai", "iravai-padi"),
    60: ("aravai", "arvai"), 70: ("debbhai", "debbai", "debhai"), 80: ("enabhai", "enabai"), 90: ("tombhai", "tombai", "thombai"),
}.items():
    _add(v, *ws)

# Native script (Hindi + Telugu)
for v, ws in {
    1: ("एक", "ఒకటి", "ఒక"), 2: ("दो", "రెండు"), 3: ("तीन", "మూడు"), 4: ("चार", "నాలుగు"), 5: ("पाँच", "पांच", "ఐదు"),
    6: ("छह", "छः", "छे", "ఆరు"), 7: ("सात", "ఏడు"), 8: ("आठ", "ఎనిమిది"), 9: ("नौ", "తొమ్మిది"), 10: ("दस", "పది"),
    20: ("बीस", "ఇరవై"), 25: ("पच्चीस",), 30: ("तीस", "ముప్పై"), 40: ("चालीस", "నలభై"), 50: ("पचास", "యాభై", "ఏభై"),
    60: ("साठ", "అరవై"), 70: ("सत्तर", "డెబ్బై"), 80: ("अस्सी", "ఎనభై"), 90: ("नब्बे", "తొంభై"),
}.items():
    _add(v, *ws)

_add(500, "ainooru", "ainuru", "ainoru", "aynooru", "ainoru")
_add(200, "renduvandalu", "rendunooru")

_MULT: dict[str, Decimal] = {}
for w in ("hundred", "sau", "vanda", "vandalu", "vandha", "nooru", "nuru", "noru", "noorlu", "nooru", "सौ", "सो", "వంద", "వందలు", "వందల", "నూరు", "vandala", "noorla"):
    _MULT[w] = D(100)
for w in ("thousand", "hazaar", "hazar", "hajar", "hajaar", "veyyi", "veyi", "veyyilu", "veyyila", "vela", "velu", "velalo", "हज़ार", "हजार", "వేయి", "వెయ్యి", "వేలు", "వేల"):
    _MULT[w] = D(1000)
for w in ("lakh", "lakhs", "lac", "lacs", "laksha", "lakshalu", "लाख", "లక్ష", "లక్షలు"):
    _MULT[w] = D(100000)
for w in ("crore", "crores", "karod", "koti", "कोरोड़", "करोड़", "కోటి"):
    _MULT[w] = D(10_000_000)

_FRACTION = {"dedh": D("1.5"), "derh": D("1.5"), "dhai": D("2.5"), "adhai": D("2.5"), "dedu": D("1.5"), "डेढ़": D("1.5"), "ढाई": D("2.5"), "sava": D("1.25"), "sawa": D("1.25"), "सवा": D("1.25")}
_HALF_PREFIX = {"sadhe", "saadhe", "saade", "sade", "साढ़े", "साढे", "साडे"}
_CONNECT = {"and", "aur", "mariyu", "और", "మరియు"}
# Words that are numbers in one language but ordinary words elsewhere: only count with a multiplier/currency.
_AMBIGUOUS = {"do", "ek", "ik", "one", "sat", "ath", "che", "edu", "aru", "tin", "tis", "bis", "dus", "pach"}


@dataclass
class Found:
    value: Decimal
    start: int
    end: int  # exclusive token index
    near_currency: bool
    text: str


def tokenize(text: str) -> list[str]:
    text = normalize_digits(text.lower())
    text = text.replace("₹", " ₹ ")
    text = re.sub(r"\brs\.?\s*(?=\d)", "rs ", text)
    text = re.sub(r"(?<=\d)\s*k\b", " k ", text)  # 5k
    text = re.sub(r"(\d)([^\d\s.,])", r"\1 \2", text)
    text = re.sub(r"([^\d\s.,])(\d)", r"\1 \2", text)
    toks: list[str] = []
    for raw in text.split():
        t = raw.strip(".,?!;:\"'()[]{}।|-/")
        if not t:
            continue
        toks.extend(_split_compound(t))
    return toks


def _split_compound(t: str) -> list[str]:
    """Telugu/Hindi speakers (and recognisers) often fuse number words: mooduveyyi = moodu + veyyi."""
    if t in _UNITS or t in _MULT or t in _FRACTION or _is_numeric(t) or not t.isascii() or len(t) < 6:
        return [t]
    for u in sorted(_UNITS, key=len, reverse=True):
        if len(u) >= 3 and t.startswith(u) and t[len(u):] in _MULT:
            return [u, t[len(u):]]
    return [t]


_NUM_RE = re.compile(r"^\d[\d,]*(\.\d+)?$")


def _is_numeric(t: str) -> bool:
    return bool(_NUM_RE.match(t))


def _num(t: str) -> Decimal:
    return D(t.replace(",", ""))


def find_amounts(text: str) -> list[Found]:
    toks = tokenize(text)
    found: list[Found] = []
    i, n = 0, len(toks)
    while i < n:
        t = toks[i]
        starts_number = _is_numeric(t) or t in _UNITS or t in _MULT or t in _FRACTION or t in _HALF_PREFIX
        if not starts_number:
            i += 1
            continue
        total, current = D(0), D(0)
        j, any_word_val, saw_mult, saw_digit, half = i, False, False, False, False
        while j < n:
            w = toks[j]
            if _is_numeric(w):
                if total or current:
                    break  # a second, separate number
                current += _num(w)
                saw_digit = True
            elif w == "k" and saw_digit:
                current *= 1000
                saw_mult = True
            elif w in _HALF_PREFIX:
                half = True
            elif w in _FRACTION:
                current += _FRACTION[w]
                any_word_val = True
            elif w in _UNITS:
                v = _UNITS[w]
                if half:
                    v += D("0.5")
                    half = False
                if saw_digit and current:
                    break
                # tens followed by units in the same run: "twenty five", "iravai aidu"
                current += v
                any_word_val = True
            elif w in _MULT:
                m = _MULT[w]
                if m >= 100000 or m == 1000:
                    total += (current or D(1)) * m
                    current = D(0)
                else:
                    current = (current or D(1)) * m
                saw_mult = True
                saw_digit = False if m >= 1000 else saw_digit
            elif w in _CONNECT and j + 1 < n and (_is_numeric(toks[j + 1]) or toks[j + 1] in _UNITS or toks[j + 1] in _MULT):
                pass
            else:
                break
            j += 1
        value = total + current
        end = j
        if end == i or (value == 0 and not (any_word_val or saw_digit)):
            i += 1
            continue
        before = toks[i - 1] if i > 0 else ""
        after = toks[end] if end < n else ""
        near = before in CURRENCY or after in CURRENCY
        single_ambiguous = (end - i == 1) and toks[i] in _AMBIGUOUS and not _is_numeric(toks[i])
        # a lone "do"/"ek"/"one"… is just a word unless money is clearly meant
        if single_ambiguous and not near:
            i = end
            continue
        found.append(Found(value=value, start=i, end=end, near_currency=near, text=" ".join(toks[i:end])))
        i = end
    return found
