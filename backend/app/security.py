"""Password hashing (scrypt, standard library) and signed session tokens (JWT, PyJWT).

These are real server-side mechanisms: passwords are salted+scrypt-hashed in the database,
tokens are HMAC-signed with a server secret, and sign-out revokes the token id server-side.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone

import jwt

_N, _R, _P = 2**14, 8, 1


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return "scrypt${}${}${}${}${}".format(
        _N, _R, _P, base64.b64encode(salt).decode(), base64.b64encode(digest).decode()
    )


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt_b64, digest_b64 = stored.split("$")
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
        actual = hashlib.scrypt(password.encode(), salt=salt, n=int(n), r=int(r), p=int(p), dklen=len(expected))
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def create_token(user_id: int, secret: str, ttl_hours: int) -> tuple[str, str, datetime]:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(hours=ttl_hours)
    jti = uuid.uuid4().hex
    token = jwt.encode(
        {"sub": str(user_id), "jti": jti, "iat": int(now.timestamp()), "exp": int(exp.timestamp())},
        secret,
        algorithm="HS256",
    )
    return token, jti, exp


def decode_token(token: str, secret: str) -> dict:
    return jwt.decode(token, secret, algorithms=["HS256"], options={"require": ["exp", "sub", "jti"]})


class LoginThrottle:
    """Tiny in-memory brute-force guard: 8 failed sign-ins per key per 5 minutes."""

    def __init__(self, limit: int = 8, window: int = 300):
        self.limit, self.window = limit, window
        self._fails: dict[str, list[float]] = {}

    def _prune(self, key: str) -> list[float]:
        now = time.time()
        fresh = [t for t in self._fails.get(key, []) if now - t < self.window]
        self._fails[key] = fresh
        return fresh

    def blocked(self, key: str) -> bool:
        return len(self._prune(key)) >= self.limit

    def record_failure(self, key: str) -> None:
        self._prune(key).append(time.time())

    def reset(self, key: str) -> None:
        self._fails.pop(key, None)
