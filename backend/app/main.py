import logging
from contextlib import asynccontextmanager

import socketio
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from app.config import get_settings
from app.cors import wrap_cors
from app.db import close_client, ensure_indexes, get_client, get_db
from app.dependencies import http_exception_handler
from app.rate_limit import limiter
from app.realtime import set_socket_server
from app.routers import admin, auth, chats, donors, notifications, requests, users
from app.socketio_events import create_socket_server, register_socket_events

logger = logging.getLogger("bloodconnect")
logging.basicConfig(level=logging.INFO)

sio = create_socket_server()
register_socket_events(sio)
set_socket_server(sio)


API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
DOCS_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "img-src 'self' data: https://fastapi.tiangolo.com; "
    "frame-ancestors 'none'; base-uri 'none'"
)


def _content_security_policy(path: str) -> str:
    if path.startswith("/docs") or path.startswith("/redoc") or path == "/openapi.json":
        return DOCS_CSP
    return API_CSP


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "geolocation=(self), camera=(), microphone=()"
        response.headers["Content-Security-Policy"] = _content_security_policy(request.url.path)
        if get_settings()["APP_ENV"] == "production":
            response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
        return response


class CombinedSecurityHeaders:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers") or [])
                extra = [
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"no-referrer"),
                ]
                message = {**message, "headers": headers + extra}
            await send(message)

        await self.app(scope, receive, send_with_headers)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    get_client()
    ensure_indexes()
    logger.info("Connected to MongoDB")
    yield
    close_client()


def create_app() -> FastAPI:
    settings = get_settings()
    docs_url = "/docs" if settings["DOCS_ENABLED"] else None
    redoc_url = "/redoc" if settings["DOCS_ENABLED"] else None
    app = FastAPI(title="BloodConnect API", lifespan=lifespan, docs_url=docs_url, redoc_url=redoc_url)
    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_request: Request, exc: RequestValidationError):
        messages = []
        for err in exc.errors():
            msg = err.get("msg", "Validation error")
            if msg.startswith("Value error, "):
                msg = msg.replace("Value error, ", "")
            messages.append(msg)
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": ", ".join(messages), "code": "VALIDATION_ERROR"},
        )

    @app.get("/health")
    def health():
        try:
            get_db().command("ping")
            db_ok = True
        except Exception:
            db_ok = False
        return JSONResponse(
            status_code=200 if db_ok else 503,
            content={
                "status": "ok" if db_ok else "degraded",
                "db": "connected" if db_ok else "disconnected",
            },
        )

    @app.get("/")
    def root():
        return {"message": "Welcome to BloodConnect API"}

    app.include_router(auth.router)
    app.include_router(donors.router)
    app.include_router(requests.router)
    app.include_router(users.router)
    app.include_router(chats.router)
    app.include_router(notifications.router)
    app.include_router(admin.router)

    return app


fastapi_app = create_app()
combined_app = CombinedSecurityHeaders(wrap_cors(socketio.ASGIApp(sio, other_asgi_app=fastapi_app)))
