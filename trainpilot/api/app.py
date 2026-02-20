from __future__ import annotations

from datetime import date

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware

from trainpilot.api.auth_schemas import AuthStatusResponse, LoginRequest
from trainpilot.api.schemas import (
    FeedbackRequest,
    FeedbackResponse,
    IntegrationStatusResponse,
    RecommendationResponse,
    RefreshResponse,
    SettingsResponse,
    SettingsUpdateRequest,
)
from trainpilot.api.security import (
    clear_session_cookie,
    require_authenticated,
    require_authenticated_or_cron,
    set_session_cookie,
    verify_password,
)
from trainpilot.bootstrap import ensure_default_user
from trainpilot.config import settings
from trainpilot.db import init_db
from trainpilot.services import (
    get_integrations_status,
    get_latest_recommendation,
    get_recommendation_for_day,
    get_settings,
    refresh_all_for_day,
    resolve_day,
    save_feedback,
    update_settings,
)

app = FastAPI(title="TrainPilot API", version="0.1.0")
allowed_origins = [o.strip() for o in settings.web_allowed_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    init_db()
    ensure_default_user()
    if not settings.web_password or not settings.web_session_secret:
        raise RuntimeError("Set TRAINPILOT_WEB_PASSWORD and TRAINPILOT_WEB_SESSION_SECRET in .env")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/auth/status", response_model=AuthStatusResponse)
def auth_status(_: object = Depends(require_authenticated)) -> AuthStatusResponse:
    return AuthStatusResponse(authenticated=True)


@app.post("/auth/login", response_model=AuthStatusResponse)
def auth_login(payload: LoginRequest, response: Response) -> AuthStatusResponse:
    if not verify_password(payload.password):
        raise HTTPException(status_code=401, detail="Invalid password")
    set_session_cookie(response)
    return AuthStatusResponse(authenticated=True)


@app.post("/auth/logout", response_model=AuthStatusResponse)
def auth_logout(response: Response) -> AuthStatusResponse:
    clear_session_cookie(response)
    return AuthStatusResponse(authenticated=False)


@app.post("/api/refresh-all", response_model=RefreshResponse)
def refresh_all(day: str = "today", _: object = Depends(require_authenticated_or_cron)) -> RefreshResponse:
    try:
        target = resolve_day(day)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="day must be 'today' or YYYY-MM-DD") from exc

    counts = refresh_all_for_day(user_id=1, day=target)
    return RefreshResponse(day=target.isoformat(), **counts)


@app.get("/api/recommendations/today", response_model=RecommendationResponse)
def get_today_recommendation(day: str = "today", _: object = Depends(require_authenticated)) -> RecommendationResponse:
    try:
        target = resolve_day(day)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="day must be 'today' or YYYY-MM-DD") from exc

    rec = get_recommendation_for_day(user_id=1, day=target)
    if rec is None:
        rec = get_latest_recommendation(user_id=1)
    if rec is None:
        raise HTTPException(status_code=404, detail="No recommendation found. Run refresh first.")

    return RecommendationResponse(
        day=rec.day.isoformat(),
        recommended_session_type=rec.recommended_session_type,
        recommended_duration_min=rec.recommended_duration_min,
        primary_window_start=rec.primary_window_start,
        primary_window_end=rec.primary_window_end,
        secondary_window_start=rec.secondary_window_start,
        secondary_window_end=rec.secondary_window_end,
        weather_note=rec.weather_note,
        reasoning_bullets=rec.reasoning_bullets,
        features_json=rec.features_json,
        decision_trace_json=rec.decision_trace_json,
        confidence=rec.confidence,
    )


@app.post("/api/feedback", response_model=FeedbackResponse)
def post_feedback(payload: FeedbackRequest, _: object = Depends(require_authenticated)) -> FeedbackResponse:
    try:
        row = save_feedback(user_id=1, rating=payload.rating, note=payload.note, day=payload.day)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return FeedbackResponse(day=row.day.isoformat(), rating=row.rating, note=row.notes)


@app.get("/api/settings", response_model=SettingsResponse)
def read_settings(_: object = Depends(require_authenticated)) -> SettingsResponse:
    return SettingsResponse(**get_settings(user_id=1))


@app.put("/api/settings", response_model=SettingsResponse)
def write_settings(payload: SettingsUpdateRequest, _: object = Depends(require_authenticated)) -> SettingsResponse:
    return SettingsResponse(**update_settings(user_id=1, payload=payload.model_dump(exclude_unset=True)))


@app.get("/api/integrations/status", response_model=IntegrationStatusResponse)
def integrations_status(_: object = Depends(require_authenticated)) -> IntegrationStatusResponse:
    return IntegrationStatusResponse(**get_integrations_status(user_id=1))
