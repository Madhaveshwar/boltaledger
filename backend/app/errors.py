"""API error type shared by services and routes."""
from __future__ import annotations

from typing import Any


class ApiError(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        fields: dict[str, str] | None = None,
        extra: dict[str, Any] | None = None,
    ):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.fields = fields or {}
        self.extra = extra or {}

    def to_json(self) -> dict[str, Any]:
        body: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.fields:
            body["fields"] = self.fields
        if self.extra:
            body.update(self.extra)
        return {"error": body}


def bad_request(message: str, code: str = "invalid_input", fields: dict[str, str] | None = None) -> ApiError:
    return ApiError(400, code, message, fields)


def not_found(what: str = "Record") -> ApiError:
    return ApiError(404, "not_found", f"{what} not found.")


def conflict(code: str, message: str, **extra: Any) -> ApiError:
    return ApiError(409, code, message, extra=extra)
