from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from sqlalchemy import select

from trainpilot.config import settings
from trainpilot.db import SessionLocal
from trainpilot.models import OAuthToken


@dataclass(frozen=True)
class OAuthConfig:
    provider: str
    client_id: str
    client_secret: str
    redirect_uri: str
    auth_url: str
    token_url: str
    scopes: list[str]


GOOGLE_CONFIG = OAuthConfig(
    provider="google",
    client_id=settings.google_client_id,
    client_secret=settings.google_client_secret,
    redirect_uri=settings.google_redirect_uri,
    auth_url="https://accounts.google.com/o/oauth2/v2/auth",
    token_url="https://oauth2.googleapis.com/token",
    scopes=["https://www.googleapis.com/auth/calendar.readonly"],
)

STRAVA_CONFIG = OAuthConfig(
    provider="strava",
    client_id=settings.strava_client_id,
    client_secret=settings.strava_client_secret,
    redirect_uri=settings.strava_redirect_uri,
    auth_url="https://www.strava.com/oauth/authorize",
    token_url="https://www.strava.com/oauth/token",
    scopes=["activity:read_all"],
)


def _post_form(url: str, form: dict[str, Any]) -> dict[str, Any]:
    encoded = urlencode(form).encode("utf-8")
    req = Request(url=url, data=encoded, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")

    with urlopen(req, timeout=20) as res:  # nosec: B310 - OAuth endpoints are fixed
        payload = res.read().decode("utf-8")
    return json.loads(payload)


def build_google_auth_url(state: str = "trainpilot-google") -> str:
    params = {
        "client_id": GOOGLE_CONFIG.client_id,
        "redirect_uri": GOOGLE_CONFIG.redirect_uri,
        "response_type": "code",
        "scope": " ".join(GOOGLE_CONFIG.scopes),
        "access_type": "offline",
        "include_granted_scopes": "true",
        "prompt": "consent",
        "state": state,
    }
    return f"{GOOGLE_CONFIG.auth_url}?{urlencode(params)}"


def build_strava_auth_url(state: str = "trainpilot-strava") -> str:
    params = {
        "client_id": STRAVA_CONFIG.client_id,
        "redirect_uri": STRAVA_CONFIG.redirect_uri,
        "response_type": "code",
        "approval_prompt": "auto",
        "scope": ",".join(STRAVA_CONFIG.scopes),
        "state": state,
    }
    return f"{STRAVA_CONFIG.auth_url}?{urlencode(params)}"


def exchange_google_code(code: str) -> dict[str, Any]:
    return _post_form(
        GOOGLE_CONFIG.token_url,
        {
            "client_id": GOOGLE_CONFIG.client_id,
            "client_secret": GOOGLE_CONFIG.client_secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": GOOGLE_CONFIG.redirect_uri,
        },
    )


def exchange_strava_code(code: str) -> dict[str, Any]:
    return _post_form(
        STRAVA_CONFIG.token_url,
        {
            "client_id": STRAVA_CONFIG.client_id,
            "client_secret": STRAVA_CONFIG.client_secret,
            "code": code,
            "grant_type": "authorization_code",
        },
    )


def refresh_strava_token(refresh_token: str) -> dict[str, Any]:
    return _post_form(
        STRAVA_CONFIG.token_url,
        {
            "client_id": STRAVA_CONFIG.client_id,
            "client_secret": STRAVA_CONFIG.client_secret,
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        },
    )


def refresh_google_token(refresh_token: str) -> dict[str, Any]:
    return _post_form(
        GOOGLE_CONFIG.token_url,
        {
            "client_id": GOOGLE_CONFIG.client_id,
            "client_secret": GOOGLE_CONFIG.client_secret,
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        },
    )


def upsert_oauth_token(user_id: int, provider: str, token_response: dict[str, Any]) -> None:
    with SessionLocal() as session:
        row = session.scalar(
            select(OAuthToken).where(OAuthToken.user_id == user_id, OAuthToken.provider == provider)
        )

        if provider == "google":
            access_token = token_response["access_token"]
            refresh_token = token_response.get("refresh_token")
            expires_at = int(time.time()) + int(token_response.get("expires_in", 3600))
            scopes = token_response.get("scope", "")
        elif provider == "strava":
            access_token = token_response["access_token"]
            refresh_token = token_response["refresh_token"]
            expires_at = int(token_response["expires_at"])
            scopes = ",".join(token_response.get("scope", STRAVA_CONFIG.scopes))
        else:
            raise ValueError(f"Unsupported provider: {provider}")

        if row is None:
            row = OAuthToken(
                user_id=user_id,
                provider=provider,
                access_token=access_token,
                refresh_token=refresh_token or "",
                expires_at=expires_at,
                scopes=scopes,
            )
            session.add(row)
        else:
            row.access_token = access_token
            if refresh_token:
                row.refresh_token = refresh_token
            row.expires_at = expires_at
            row.scopes = scopes

        session.commit()


def get_oauth_token_row(user_id: int, provider: str) -> OAuthToken | None:
    with SessionLocal() as session:
        return session.scalar(
            select(OAuthToken).where(OAuthToken.user_id == user_id, OAuthToken.provider == provider)
        )


def get_valid_access_token(user_id: int, provider: str) -> str:
    row = get_oauth_token_row(user_id=user_id, provider=provider)
    if row is None:
        raise RuntimeError(f"No OAuth token found for provider={provider}. Run auth flow first.")

    now = int(time.time())
    if row.expires_at - now > 120:
        return row.access_token

    if not row.refresh_token:
        raise RuntimeError(f"Token for provider={provider} is expiring and has no refresh token.")

    if provider == "google":
        refreshed = refresh_google_token(row.refresh_token)
    elif provider == "strava":
        refreshed = refresh_strava_token(row.refresh_token)
    else:
        raise ValueError(f"Unsupported provider: {provider}")

    upsert_oauth_token(user_id=user_id, provider=provider, token_response=refreshed)
    updated = get_oauth_token_row(user_id=user_id, provider=provider)
    if updated is None:
        raise RuntimeError(f"Unable to load refreshed token for provider={provider}")
    return updated.access_token
