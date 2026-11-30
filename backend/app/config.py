"""Runtime configuration, read from environment variables (and an optional .env file).

Nothing secret is ever sent to the browser: AI / transcription keys are only read here,
on the server.
"""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from datetime import timedelta, timezone
from pathlib import Path

try:  # python-dotenv is optional
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
except Exception:  # pragma: no cover
    pass

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent


def _bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    db_path: str
    jwt_secret: str
    jwt_secret_is_generated: bool
    token_ttl_hours: int
    demo_mode: bool
    gemini_api_key: str | None
    gemini_model: str
    openai_api_key: str | None
    whisper_model: str
    static_dir: str
    tz_offset_minutes: int
    cors_origins: tuple[str, ...]

    @property
    def tz(self) -> timezone:
        return timezone(timedelta(minutes=self.tz_offset_minutes))


def _resolve_secret(data_dir: Path) -> tuple[str, bool]:
    env_secret = os.environ.get("BOLTA_JWT_SECRET")
    if env_secret and len(env_secret) >= 24:
        return env_secret, False
    # Development convenience: generate once and keep it next to the database so that
    # sessions survive a restart. Production deployments must set BOLTA_JWT_SECRET.
    data_dir.mkdir(parents=True, exist_ok=True)
    secret_file = data_dir / ".jwt_secret"
    if secret_file.exists():
        return secret_file.read_text().strip(), True
    secret = secrets.token_urlsafe(48)
    secret_file.write_text(secret)
    try:
        secret_file.chmod(0o600)
    except OSError:  # pragma: no cover
        pass
    return secret, True


def get_settings() -> Settings:
    db_path = os.environ.get("BOLTA_DB_PATH") or str(BACKEND_DIR / "data" / "boltaledger.db")
    data_dir = Path(db_path).resolve().parent
    secret, generated = _resolve_secret(data_dir)
    return Settings(
        db_path=db_path,
        jwt_secret=secret,
        jwt_secret_is_generated=generated,
        token_ttl_hours=int(os.environ.get("BOLTA_TOKEN_TTL_HOURS", "72")),
        demo_mode=_bool("BOLTA_DEMO_MODE", True),
        gemini_api_key=os.environ.get("GEMINI_API_KEY") or None,
        gemini_model=os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"),
        openai_api_key=os.environ.get("OPENAI_API_KEY") or None,
        whisper_model=os.environ.get("WHISPER_MODEL", "whisper-1"),
        static_dir=os.environ.get("BOLTA_STATIC_DIR") or str(PROJECT_DIR / "frontend" / "dist"),
        tz_offset_minutes=int(os.environ.get("BOLTA_TZ_OFFSET_MIN", "330")),  # IST
        cors_origins=tuple(
            o.strip()
            for o in os.environ.get(
                "BOLTA_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
            ).split(",")
            if o.strip()
        ),
    )
