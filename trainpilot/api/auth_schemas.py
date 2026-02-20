from __future__ import annotations

from pydantic import BaseModel


class LoginRequest(BaseModel):
    password: str


class AuthStatusResponse(BaseModel):
    authenticated: bool
