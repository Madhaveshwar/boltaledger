"""BoltaLedger application factory: API routes + static single-page frontend."""
from __future__ import annotations

import logging
from pathlib import Path

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route

from .api import ROUTES, AppContext
from .config import Settings, get_settings
from .db import Database
from .errors import ApiError
from .nlp.llm import Providers
from .security import LoginThrottle

log = logging.getLogger("boltaledger")

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; img-src 'self' data: blob:; media-src 'self' blob:; "
    "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)


class SecurityHeaders:
    """Pure-ASGI middleware adding conservative security headers to every response."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = message.setdefault("headers", [])
                for k, v in (
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"strict-origin-when-cross-origin"),
                    (b"permissions-policy", b"microphone=(self), camera=(), geolocation=()"),
                    (b"content-security-policy", CSP.encode()),
                ):
                    headers.append((k, v))
                if scope["path"].startswith("/api/"):
                    headers.append((b"cache-control", b"no-store"))
            await send(message)

        await self.app(scope, receive, send_wrapper)


def create_app(settings: Settings | None = None) -> Starlette:
    settings = settings or get_settings()
    db = Database(settings.db_path)
    db.init()
    ctx = AppContext(db=db, settings=settings, providers=Providers(settings), throttle=LoginThrottle(), public_hits={})
    static = Path(settings.static_dir)

    async def spa(request: Request) -> Response:
        rel = request.path_params.get("path", "")
        if rel.startswith("api/") or rel == "api":
            return JSONResponse({"error": {"code": "not_found", "message": "Unknown API endpoint."}}, status_code=404)
        if rel:
            candidate = (static / rel).resolve()
            if static.resolve() in candidate.parents and candidate.is_file():
                headers = {"Cache-Control": "public, max-age=31536000, immutable"} if rel.startswith("assets/") else {}
                return FileResponse(candidate, headers=headers)
        index = static / "index.html"
        if index.is_file():
            return FileResponse(index, headers={"Cache-Control": "no-cache"})
        return JSONResponse(
            {"error": {"code": "frontend_not_built", "message": "The frontend isn't built yet. Run `npm run build` in /frontend, or use the dev server."}},
            status_code=503,
        )

    async def api_not_found(request: Request) -> Response:
        return JSONResponse({"error": {"code": "not_found", "message": "Unknown API endpoint."}}, status_code=404)

    async def api_error_handler(request: Request, exc: Exception) -> Response:
        if isinstance(exc, ApiError):
            return JSONResponse(exc.to_json(), status_code=exc.status)
        log.exception("Unhandled error on %s", request.url.path)
        return JSONResponse({"error": {"code": "server_error", "message": "Something went wrong on our side. Please try again."}}, status_code=500)

    app = Starlette(
        routes=[*ROUTES, Route("/api/{rest:path}", api_not_found), Route("/{path:path}", spa, methods=["GET", "HEAD"])],
        middleware=[
            Middleware(SecurityHeaders),
            Middleware(
                CORSMiddleware,
                allow_origins=list(settings.cors_origins),
                allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                allow_headers=["Authorization", "Content-Type"],
            ),
        ],
        exception_handlers={Exception: api_error_handler},
    )
    app.state.ctx = ctx
    if settings.jwt_secret_is_generated:
        log.warning("BOLTA_JWT_SECRET is not set; using a generated development secret stored in backend/data/.jwt_secret.")
    return app


app = create_app()
