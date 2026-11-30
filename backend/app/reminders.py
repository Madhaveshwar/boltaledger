"""Polite payment-reminder messages (English, Hindi, Telugu). Messages are only *generated*:
nothing is sent. The optional WhatsApp link just opens a prepared chat for the shopkeeper to send."""
from __future__ import annotations

import re
from urllib.parse import quote

from .money import inr

# (lang, script, tone) -> template
_T = {
    ("en", "native", "gentle"): "Hello {name}, this is a gentle reminder from {shop}. {amt} is pending on your account{since}. Please pay whenever convenient. Thank you! 🙏",
    ("en", "native", "firm"): "Hello {name}, your account at {shop} has {amt} pending{since}. Kindly clear it at the earliest. Thank you.",
    ("hi", "native", "gentle"): "नमस्ते {name} जी, {shop} की तरफ से एक छोटा सा रिमाइंडर। आपके खाते में {amt} बाकी है{since}। कृपया सुविधा अनुसार भुगतान कर दें। धन्यवाद! 🙏",
    ("hi", "native", "firm"): "नमस्ते {name} जी, {shop} में आपके खाते में {amt} बाकी है{since}। कृपया जल्द से जल्द भुगतान करें। धन्यवाद।",
    ("hi", "roman", "gentle"): "Namaste {name} ji, {shop} ki taraf se ek chhota sa reminder. Aapke khate me {amt} baaki hai{since}. Kripya suvidha anusaar payment kar dein. Dhanyavaad! 🙏",
    ("hi", "roman", "firm"): "Namaste {name} ji, {shop} me aapke khate me {amt} baaki hai{since}. Kripya jald se jald payment karein. Dhanyavaad.",
    ("te", "native", "gentle"): "నమస్తే {name} గారు, {shop} నుండి చిన్న రిమైండర్. మీ ఖాతాలో {amt} బాకీ ఉంది{since}. మీకు వీలైనప్పుడు చెల్లించండి. ధన్యవాదాలు! 🙏",
    ("te", "native", "firm"): "నమస్తే {name} గారు, {shop} లో మీ ఖాతాలో {amt} బాకీ ఉంది{since}. దయచేసి త్వరగా చెల్లించగలరు. ధన్యవాదాలు.",
    ("te", "roman", "gentle"): "Namaste {name} garu, {shop} nundi chinna reminder. Mee khata lo {amt} baaki undi{since}. Meeku veelainappudu chellinchandi. Dhanyavaadaalu! 🙏",
    ("te", "roman", "firm"): "Namaste {name} garu, {shop} lo mee khata lo {amt} baaki undi{since}. Dayachesi tvaraga chellinchagalaru. Dhanyavaadaalu.",
}
_SINCE = {
    "en": " (last entry {date})",
    "hi": " (आखिरी एंट्री {date})",
    "te": " (చివరి ఎంట్రీ {date})",
}
_SINCE_ROMAN = {"hi": " (aakhri entry {date})", "te": " (chivari entry {date})"}


def build_reminder(
    *, name: str, shop: str, balance_paise: int, last_date: str | None, language: str, script: str, tone: str, phone: str | None
) -> dict:
    language = language if language in ("en", "hi", "te") else "en"
    tone = tone if tone in ("gentle", "firm") else "gentle"
    script = "native" if language == "en" else (script if script in ("native", "roman") else "native")
    since_t = _SINCE_ROMAN[language] if script == "roman" and language in _SINCE_ROMAN else _SINCE[language]
    since = since_t.format(date=last_date) if last_date else ""
    text = _T[(language, script, tone)].format(name=name, shop=shop or "our shop", amt=inr(balance_paise), since=since)
    return {"text": text, "whatsapp_url": _whatsapp_url(phone, text), "language": language, "script": script, "tone": tone}


def _whatsapp_url(phone: str | None, text: str) -> str | None:
    if not phone:
        return None
    digits = re.sub(r"\D", "", phone)
    if len(digits) == 10:
        digits = "91" + digits
    if not (11 <= len(digits) <= 15):
        return None
    return f"https://wa.me/{digits}?text={quote(text)}"
