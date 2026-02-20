# Deploy Guide (Phase 3)

## Security model
- Web dashboard/API uses password login.
- API sets an `HttpOnly` session cookie (`tp_session`).
- Normal `/api/*` routes require an authenticated session cookie.
- Scheduler can call `POST /api/refresh-all` using `X-TrainPilot-Cron-Token`.

## Required env vars
- `TRAINPILOT_DATABASE_URL`
- `TRAINPILOT_WEB_PASSWORD`
- `TRAINPILOT_WEB_SESSION_SECRET`
- `TRAINPILOT_CRON_TOKEN`
- `TRAINPILOT_WEB_ALLOWED_ORIGINS` (comma-separated, include frontend URL)
- `TRAINPILOT_GOOGLE_CLIENT_ID`
- `TRAINPILOT_GOOGLE_CLIENT_SECRET`
- `TRAINPILOT_GOOGLE_REDIRECT_URI`
- `TRAINPILOT_STRAVA_CLIENT_ID`
- `TRAINPILOT_STRAVA_CLIENT_SECRET`
- `TRAINPILOT_STRAVA_REDIRECT_URI`

## Render deploy
1. Create a new Blueprint deploy from `render.yaml`.
2. Set sensitive vars marked `sync: false`.
3. Set `TRAINPILOT_API_URL` for the cron service to your API URL.
4. Ensure Google/Strava OAuth redirect URIs point to your deployed API callback host.
5. Set `TRAINPILOT_WEB_ALLOWED_ORIGINS` to your frontend URL, for example:
   - `https://trainpilot-web.vercel.app`

## Railway deploy
1. Create Postgres plugin and copy connection URL into `TRAINPILOT_DATABASE_URL`.
2. Deploy API service with start command: `trainpilot-api`.
3. Add env vars listed above.
4. Configure a scheduled HTTP call to:
   - `POST https://<api-host>/api/refresh-all?day=today`
   - Header: `X-TrainPilot-Cron-Token: <TRAINPILOT_CRON_TOKEN>`

## Frontend deploy
- Deploy `web/` separately (Vercel/Render static web service).
- Set `NEXT_PUBLIC_API_BASE_URL` to the API base URL.
