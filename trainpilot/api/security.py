from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import dataclass

from fastapi import Header, HTTPException, Request, Response

from trainpilot.config import settings


@dataclass(frozen=True)
class SessionPayload:
    exp: int


def _secret() -> str:
    if not settings.web_session_secret:
        raise RuntimeError("TRAINPILOT_WEB_SESSION_SECRET must be set")
    return settings.web_session_secret


def _password() -> str:
    if not settings.web_password:
        raise RuntimeError("TRAINPILOT_WEB_PASSWORD must be set")
    return settings.web_password


def verify_password(candidate: str) -> bool:
    expected = _password().encode("utf-8")
    provided = candidate.encode("utf-8")
    return hmac.compare_digest(expected, provided)


def _sign(body: str) -> str:
    digest = hmac.new(_secret().encode("utf-8"), body.encode("utf-8"), hashlib.sha256).hexdigest()
    return digest


def mint_session_cookie(max_age_seconds: int = 60 * 60 * 24 * 7) -> str:
    exp = int(time.time()) + max_age_seconds
    body = f"exp:{exp}"
    signature = _sign(body)
    return f"{body}.{signature}"


def verify_session_cookie(value: str) -> SessionPayload:
    if "." not in value:
        raise HTTPException(status_code=401, detail="Invalid session")
    body, signature = value.rsplit(".", 1)
    if not hmac.compare_digest(_sign(body), signature):
        raise HTTPException(status_code=401, detail="Invalid session")

    if not body.startswith("exp:"):
        raise HTTPException(status_code=401, detail="Invalid session")

    exp = int(body.split(":", 1)[1])
    if exp < int(time.time()):
        raise HTTPException(status_code=401, detail="Session expired")

    return SessionPayload(exp=exp)


def require_authenticated(request: Request) -> SessionPayload:
    cookie = request.cookies.get("tp_session")
    if not cookie:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return verify_session_cookie(cookie)


def require_authenticated_or_cron(
    request: Request,
    x_trainpilot_cron_token: str | None = Header(default=None),
) -> SessionPayload | None:
    if x_trainpilot_cron_token and settings.cron_token:
        if hmac.compare_digest(x_trainpilot_cron_token, settings.cron_token):
            return None
    return require_authenticated(request)


def set_session_cookie(response: Response) -> None:
    secure = settings.environment.lower() in {"prod", "production"}
    same_site = "none" if secure else "lax"
    response.set_cookie(
        key="tp_session",
        value=mint_session_cookie(),
        httponly=True,
        secure=secure,
        samesite=same_site,
        max_age=60 * 60 * 24 * 7,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key="tp_session", path="/")
