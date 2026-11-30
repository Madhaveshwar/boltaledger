"""Light-weight transliteration (Devanagari, Telugu → Latin) and a phonetic key.

Speech recognition for te-IN / hi-IN usually returns native-script text, while shopkeepers
often type customer names in Latin letters. Reducing both to the same consonant skeleton lets
"రమేష్", "रमेश", "Ramesh" and "Ramesh" all resolve to the same customer.
"""
from __future__ import annotations

import re
import unicodedata

_DEV_CONS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
    "ष": "sh", "स": "s", "ह": "h", "ळ": "l", "क़": "q", "ख़": "kh", "ग़": "g", "ज़": "z", "ड़": "r", "ढ़": "rh", "फ़": "f",
}
_DEV_VOWELS = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo", "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऑ": "o",
}
_DEV_MATRA = {
    "ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo", "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ॉ": "o",
}
_TEL_CONS = {
    "క": "k", "ఖ": "kh", "గ": "g", "ఘ": "gh", "ఙ": "n", "చ": "ch", "ఛ": "chh", "జ": "j", "ఝ": "jh", "ఞ": "n",
    "ట": "t", "ఠ": "th", "డ": "d", "ఢ": "dh", "ణ": "n", "త": "t", "థ": "th", "ద": "d", "ధ": "dh", "న": "n",
    "ప": "p", "ఫ": "ph", "బ": "b", "భ": "bh", "మ": "m", "య": "y", "ర": "r", "ల": "l", "వ": "v", "శ": "sh",
    "ష": "sh", "స": "s", "హ": "h", "ళ": "l", "ఱ": "r",
}
_TEL_VOWELS = {
    "అ": "a", "ఆ": "aa", "ఇ": "i", "ఈ": "ee", "ఉ": "u", "ఊ": "oo", "ఋ": "ri", "ఎ": "e", "ఏ": "ee", "ఐ": "ai",
    "ఒ": "o", "ఓ": "oo", "ఔ": "au",
}
_TEL_MATRA = {
    "ా": "aa", "ి": "i", "ీ": "ee", "ు": "u", "ూ": "oo", "ృ": "ri", "ె": "e", "ే": "ee", "ై": "ai", "ొ": "o", "ో": "oo", "ౌ": "au",
}
_SIGNS = {"\u0901": "n", "\u0902": "n", "\u0903": "h", "\u0C01": "n", "\u0C02": "n", "\u0C03": "h"}
_VIRAMA = {"्", "్"}
_NUKTA = "़"

_DIGITS = str.maketrans(
    {**{chr(0x966 + i): str(i) for i in range(10)}, **{chr(0xC66 + i): str(i) for i in range(10)},
     **{chr(0x660 + i): str(i) for i in range(10)}}
)

_SCRIPT_TABLES = {
    "dev": (_DEV_CONS, _DEV_VOWELS, _DEV_MATRA, True),   # (cons, vowels, matras, delete word-final schwa)
    "tel": (_TEL_CONS, _TEL_VOWELS, _TEL_MATRA, False),
}


def _script_of(ch: str) -> str | None:
    o = ord(ch)
    if 0x900 <= o <= 0x97F:
        return "dev"
    if 0xC00 <= o <= 0xC7F:
        return "tel"
    return None


def has_indic(text: str) -> bool:
    return any(_script_of(c) for c in text)


def normalize_digits(text: str) -> str:
    return text.translate(_DIGITS)


def _translit_word(word: str, script: str) -> str:
    cons, vowels, matras, drop_schwa = _SCRIPT_TABLES[script]
    out: list[str] = []
    chars = list(unicodedata.normalize("NFC", word))
    i, n = 0, len(chars)
    while i < n:
        ch = chars[i]
        if i + 1 < n and chars[i + 1] == _NUKTA and (ch + _NUKTA) in cons:
            ch = ch + _NUKTA
            i += 1
        if ch in cons:
            out.append(cons[ch])
            nxt = chars[i + 1] if i + 1 < n else ""
            if nxt in _VIRAMA:
                i += 1  # no inherent vowel
            elif nxt in matras:
                out.append(matras[nxt])
                i += 1
            else:
                last = i + 1 >= n or (i + 1 < n and chars[i + 1] in _SIGNS and i + 2 >= n)
                if not (drop_schwa and last):
                    out.append("a")
        elif ch in vowels:
            out.append(vowels[ch])
        elif ch in _SIGNS:
            out.append(_SIGNS[ch])
        elif ch in matras or ch in _VIRAMA or ch == _NUKTA:
            pass
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def to_latin(text: str) -> str:
    """Transliterate any Devanagari/Telugu words to Latin; leave everything else untouched."""
    text = normalize_digits(text)
    if not has_indic(text):
        return text

    def repl(m: re.Match) -> str:
        w = m.group(0)
        script = next((s for s in (_script_of(c) for c in w) if s), None)
        return _translit_word(w, script) if script else w

    # a "word" = run of non-space, non-ASCII-punct chars
    return re.sub(r"[^\s.,?!;:\"'()\[\]{}।|]+", repl, text)


_RULES = [
    (r"sh|ss|ch|z|x", lambda m: {"sh": "s", "ss": "s", "ch": "c", "z": "j", "x": "k"}[m.group(0)]),
    (r"[bcdfgjkpt]h", lambda m: m.group(0)[0]),
]


def phonetic_key(word: str) -> str:
    """Consonant skeleton: ramesh / ramesh / రమేష్ → 'rms'. Keeps the first letter even if a vowel."""
    w = to_latin(word).lower()
    w = re.sub(r"[^a-z]", "", w)
    if not w:
        return ""
    w = w.replace("w", "v").replace("q", "k").replace("y", "i")
    for pat, fn in _RULES:
        w = re.sub(pat, fn, w)
    w = re.sub(r"[nm](?=[bcdfgjklpqrstvz])", "", w)  # nasal before a consonant (Ve-n-kat) is not stressed
    first = w[0]
    rest = re.sub(r"[aeiouh]", "", w[1:])
    key = first + rest
    key = re.sub(r"(.)\1+", r"\1", key)
    return key
