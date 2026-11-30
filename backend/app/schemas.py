"""Request bodies (pydantic v2). Validation messages are written for end users."""
from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

LANGS = ("en", "hi", "te")
BUSINESS_TYPES = ("grocery", "kirana", "vegetables", "dairy", "tailor", "medical", "hardware", "stationery", "tea_stall", "other")


class Base(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)


class SignupIn(Base):
    email: str = Field(max_length=120)
    password: str = Field(max_length=128)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]{2,}", v):
            raise ValueError("Enter a valid email address.")
        return v

    @field_validator("password")
    @classmethod
    def _pw(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Use at least 8 characters.")
        if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
            raise ValueError("Include at least one letter and one number.")
        return v


class LoginIn(Base):
    email: str = Field(max_length=120)
    password: str = Field(max_length=128)


class PasswordChangeIn(Base):
    current_password: str = Field(max_length=128)
    new_password: str = Field(max_length=128)

    @field_validator("new_password")
    @classmethod
    def _pw(cls, v: str) -> str:
        return SignupIn._pw(v)  # type: ignore[attr-defined]


class DeleteAccountIn(Base):
    password: str = Field(max_length=128)


class ProfileIn(Base):
    shop_name: str | None = Field(default=None, max_length=80)
    owner_name: str | None = Field(default=None, max_length=80)
    business_type: str | None = None
    language: Literal["en", "hi", "te"] | None = None
    currency: Literal["INR"] | None = None
    phone: str | None = None
    voice_replies: bool | None = None
    voice_rate: float | None = Field(default=None, ge=0.6, le=1.4)
    transcription: Literal["browser", "cloud"] | None = None

    @field_validator("business_type")
    @classmethod
    def _bt(cls, v: str | None) -> str | None:
        if v is not None and v not in BUSINESS_TYPES:
            raise ValueError("Choose a business type from the list.")
        return v


class OnboardingIn(Base):
    shop_name: str = Field(min_length=1, max_length=80)
    owner_name: str = Field(min_length=1, max_length=80)
    business_type: str = "grocery"
    language: Literal["en", "hi", "te"] = "en"
    currency: Literal["INR"] = "INR"
    phone: str | None = None
    load_sample_data: bool = False

    @field_validator("business_type")
    @classmethod
    def _bt(cls, v: str) -> str:
        if v not in BUSINESS_TYPES:
            raise ValueError("Choose a business type from the list.")
        return v


class CustomerIn(Base):
    name: str
    phone: str | None = None
    notes: str | None = Field(default=None, max_length=300)


class CustomerPatch(Base):
    name: str | None = None
    phone: str | None = None
    notes: str | None = Field(default=None, max_length=300)


class TxnIn(Base):
    customer_id: int
    type: Literal["credit", "payment", "adjustment"]
    amount: Any  # rupees; validated into paise by money.to_paise (adjustments may be negative)
    description: str | None = Field(default=None, max_length=200)
    occurred_at: str | None = None
    idempotency_key: str | None = Field(default=None, max_length=64)
    allow_duplicate: bool = False


class TxnPatch(Base):
    type: Literal["credit", "payment"] | None = None
    amount: Any = None
    description: str | None = Field(default=None, max_length=200)
    occurred_at: str | None = None


class ReverseIn(Base):
    reason: str | None = Field(default=None, max_length=200)


class ReminderIn(Base):
    customer_id: int
    language: Literal["en", "hi", "te"] = "en"
    script: Literal["native", "roman"] = "native"
    tone: Literal["gentle", "firm"] = "gentle"


class InterpretIn(Base):
    text: str = Field(max_length=600)
    language: Literal["en", "hi", "te", "hinglish", "tanglish"] = "en"
    context: dict | None = None
    voice_confirm: bool = False


class TtsIn(Base):
    text: str = Field(min_length=1, max_length=500)
    lang: Literal["en-IN", "hi-IN", "te-IN"] = "en-IN"
    rate: float = Field(default=1.0, ge=0.6, le=1.4)


class ConfirmIn(Base):
    pending_id: str = Field(max_length=64)
    allow_duplicate: bool = False


class CancelIn(Base):
    pending_id: str = Field(max_length=64)


class DemoInterpretIn(Base):
    text: str = Field(max_length=300)
    language: Literal["en", "hi", "te", "hinglish", "tanglish"] = "en"
    context: dict | None = None
    log: list[dict] = Field(default_factory=list, max_length=40)


class DemoConfirmIn(Base):
    summary: dict
    language: Literal["en", "hi", "te", "hinglish", "tanglish"] = "en"
    log: list[dict] = Field(default_factory=list, max_length=40)
