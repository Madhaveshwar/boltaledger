"""Server-side text-to-speech fallback for languages the visitor's device can't speak.

Windows/Android/iOS browsers often have no Telugu (te-IN) or Hindi (hi-IN) voice installed, and then
`speechSynthesis` silently reads Telugu with an English voice. When that happens the frontend asks
this module for an MP3 instead.

Engines (all optional, imported lazily; the app works without any of them):
  edge  - `edge-tts`  (Microsoft neural voices te-IN-ShrutiNeural / te-IN-MohanNeural, hi-IN-SwaraNeural ...)
  gtts  - `gTTS`      (Google Translate voice; plain but understandable Telugu/Hindi)
Both need outbound internet from the SERVER. No API key is required and nothing is sent from the browser.
Set BOLTA_TTS=off to disable, or edge / gtts to force one engine.
"""
from __future__ import annotations

import asyncio
import importlib.util
import io
import os
import threading
import time
from collections import OrderedDict, defaultdict, deque

VOICES = {
    "te-IN": ["te-IN-ShrutiNeural", "te-IN-MohanNeural"],
    "hi-IN": ["hi-IN-SwaraNeural", "hi-IN-MadhurNeural"],
    "en-IN": ["en-IN-NeerjaNeural", "en-IN-PrabhatNeural"],
}
GTTS_LANG = {"te-IN": ("te", "com"), "hi-IN": ("hi", "com"), "en-IN": ("en", "co.in")}
LANGS = tuple(VOICES)
MAX_CHARS = 500


class TTSError(RuntimeError):
    pass


def _have(mod: str) -> bool:
    try:
        return importlib.util.find_spec(mod) is not None
    except (ImportError, ValueError):  # pragma: no cover
        return False


def engines() -> list[str]:
    """Engines usable on this server, in order of preference."""
    mode = os.environ.get("BOLTA_TTS", "auto").strip().lower()
    if mode in {"off", "0", "false", "no"}:
        return []
    found = []
    if _have("edge_tts"):
        found.append("edge")
    if _have("gtts"):
        found.append("gtts")
    return [e for e in found if mode in {"auto", "", e}]


def status() -> dict:
    e = engines()
    return {"available": bool(e), "engine": e[0] if e else None, "engines": e, "langs": list(LANGS)}


def _edge(text: str, lang: str, rate: float) -> bytes:
    import edge_tts  # type: ignore

    pct = max(-40, min(40, round((rate - 1) * 100)))

    async def run(voice: str) -> bytes:
        comm = edge_tts.Communicate(text, voice, rate=f"{pct:+d}%")
        buf = bytearray()
        async for chunk in comm.stream():
            if chunk.get("type") == "audio":
                buf += chunk["data"]
        return bytes(buf)

    last: Exception | None = None
    for voice in VOICES[lang]:
        try:
            data = asyncio.run(asyncio.wait_for(run(voice), timeout=15))
            if data:
                return data
        except Exception as e:  # network error, voice unavailable ...
            last = e
    raise TTSError(f"edge-tts failed: {type(last).__name__ if last else 'empty audio'}")


def _gtts(text: str, lang: str, rate: float) -> bytes:
    from gtts import gTTS  # type: ignore

    code, tld = GTTS_LANG[lang]
    try:
        fp = io.BytesIO()
        gTTS(text=text, lang=code, tld=tld, slow=rate < 0.8).write_to_fp(fp)
        data = fp.getvalue()
    except Exception as e:
        raise TTSError(f"gTTS failed: {type(e).__name__}") from e
    if not data:
        raise TTSError("gTTS returned no audio")
    return data


_ENGINE_FN = {"edge": _edge, "gtts": _gtts}

# small cache so repeated replies ("Done!") cost nothing, plus a per-user limiter against abuse
_cache: "OrderedDict[tuple, bytes]" = OrderedDict()
_lock = threading.Lock()
_hits: dict[int, deque] = defaultdict(deque)


def _limit(user_id: int, per_minute: int = 40) -> bool:
    now = time.monotonic()
    with _lock:
        q = _hits[user_id]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= per_minute:
            return False
        q.append(now)
        return True


def synthesize(user_id: int, text: str, lang: str, rate: float = 1.0) -> tuple[bytes, str]:
    """Returns (mp3 bytes, engine used). Raises TTSError if nothing can speak it."""
    if lang not in VOICES:
        raise TTSError("Unsupported language")
    text = " ".join(text.split())[:MAX_CHARS]
    if not text:
        raise TTSError("Nothing to speak")
    avail = engines()
    if not avail:
        raise TTSError("No text-to-speech engine is installed on the server")
    key = (lang, text, round(rate, 1))
    with _lock:
        hit = _cache.get(key)
        if hit is not None:
            _cache.move_to_end(key)
            return hit[0], hit[1]
    if not _limit(user_id):
        raise TTSError("Too many speech requests. Please wait a moment.")
    last: TTSError | None = None
    for name in avail:
        try:
            data = _ENGINE_FN[name](text, lang, rate)
        except TTSError as e:
            last = e
            continue
        with _lock:
            _cache[key] = (data, name)  # type: ignore[assignment]
            while len(_cache) > 64:
                _cache.popitem(last=False)
        return data, name
    raise last or TTSError("Speech synthesis failed")
