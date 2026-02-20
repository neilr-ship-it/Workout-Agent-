# TrainPilot

CLI-first training planner using Strava + Google Calendar + NWS weather.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
cp .env.example .env
```

Set credentials in `.env`.

```bash
trainpilot init-db
trainpilot configure-user --timezone America/Los_Angeles --home-lat 47.6062 --home-lon -122.3321 --calendar-ids 'primary,neilr11@uw.edu'
```

## OAuth flow

Google:
```bash
trainpilot auth google-url
# open URL, approve, copy code param from redirect URL
trainpilot auth google-exchange '<GOOGLE_CODE>'
```

Strava:
```bash
trainpilot auth strava-url
# open URL, approve, copy code param from redirect URL
trainpilot auth strava-exchange '<STRAVA_CODE>'
```

## Current commands

```bash
trainpilot init-db
trainpilot configure-user
trainpilot ingest-strava
trainpilot ingest-calendar
trainpilot calendar-list
trainpilot freebusy-debug --day today
trainpilot events-debug --day today
trainpilot ingest-weather
trainpilot features
trainpilot generate
trainpilot refresh-all --day today
trainpilot dry-run
trainpilot today
trainpilot rate --rating 1 --note "useful" --day latest
trainpilot auth google-url
trainpilot auth google-exchange '<code>'
trainpilot auth strava-url
trainpilot auth strava-exchange '<code>'
```

## API server (Phase 1 web migration)

```bash
pip install -e '.[dev]'
trainpilot-api
```

Server runs on `http://localhost:8000`.
All `/api/*` routes require web login or cron token.

Key endpoints:

```bash
curl http://localhost:8000/health
curl -i -c cookies.txt -X POST http://localhost:8000/auth/login \\
  -H "Content-Type: application/json" \\
  -d '{"password":"trainpilot-local-password"}'
curl -b cookies.txt "http://localhost:8000/api/recommendations/today?day=today"
curl -X POST "http://localhost:8000/api/refresh-all?day=today" \\
  -H "X-TrainPilot-Cron-Token: trainpilot-local-cron-token"
curl -b cookies.txt -X POST http://localhost:8000/api/feedback \\
  -H "Content-Type: application/json" \\
  -d '{"rating":-1,"note":"too hard for weekday","day":"latest"}'
curl -b cookies.txt http://localhost:8000/api/settings
curl -b cookies.txt -X PUT http://localhost:8000/api/settings \\
  -H "Content-Type: application/json" \\
  -d '{"min_workout_minutes":40,"preferred_calendars_json":["primary","neilr11@uw.edu"]}'
curl -b cookies.txt http://localhost:8000/api/integrations/status
```

Deployment and scheduling notes are in `/Users/neilraigandhi/Desktop/workoutagent/docs/deploy.md`.
