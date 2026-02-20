# TrainPilot v1 Implementation Plan

## Locked decisions
- No LLM calls in v1 recommendation path.
- CLI-first UX (`trainpilot today`, `trainpilot rate`).
- Scheduler is optional for v1 done; implement after core quality is stable.
- Google Calendar strategy: query `primary` plus `user_settings.preferred_calendars_json`.
- Weather normalization in v1 uses NWS periods (time blocks), not forced hourly.

## Milestones
1. Foundation
- Project skeleton
- SQLite schema
- User settings defaults
- Run logging scaffolding

2. Strava ingestion
- OAuth + token refresh
- Pull 14-day activities
- Normalize + persist
- Compute training-load features

3. Calendar windows
- OAuth + FreeBusy query
- Busy block inflation by buffer
- Free-window computation + ranking

4. Weather periods
- NWS points -> forecast
- Normalize periods
- Window overlap scoring

5. Rules engine + output
- Session decision (REST/EASY/HARD/LONG)
- Duration + window selection
- Output contract
- Persist recommendation with feature snapshot and decision trace

6. Feedback loop
- `trainpilot rate +1/-1 \"note\"`
- Store feedback
- Add simple adaptation constraints

## Immediate next engineering tasks
1. Add Alembic migrations instead of `create_all`.
2. Implement provider clients: Strava, Google Calendar, NWS.
3. Implement feature extraction and deterministic decision engine.
4. Add golden scenario tests.
