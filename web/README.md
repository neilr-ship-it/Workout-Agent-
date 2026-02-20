# TrainPilot Web

## Local run

```bash
cd /Users/neilraigandhi/Desktop/workoutagent/web
cp .env.local.example .env.local
npm install
npm run dev
```

Open `http://localhost:3000`.

This frontend expects the API server on `http://localhost:8000`.
The first screen is a login prompt; use `TRAINPILOT_WEB_PASSWORD` from your backend `.env`.
