# UrjaNetra

UrjaNetra is an AI energy co-pilot for Indian SME factories. It measures energy for each machine and each tonne produced, detects waste and early motor faults, plans melting into cheaper tariff hours, asks a supervisor to approve every change, and verifies each saving only when output and quality hold.

This repository holds the Phase 2 prototype for the Schneider Electric Yuva Yodha Energy Tech Hackathon 2026 (Challenge 04: Smart Manufacturing), built by team NOT_SOMEONE_IMPORTANT, IIT (ISM) Dhanbad.

**All plant data in this prototype is simulated.** No data from a real factory is used.

## Repository layout

| Path | Contents |
|---|---|
| `backend/` | Python 3.12 package `urjanetra` (managed with uv) |
| `frontend/` | React, TypeScript and Vite dashboard |
| `.github/workflows/ci.yml` | Lint, type checks, tests and build on every push |

## Run locally

You need [uv](https://docs.astral.sh/uv/) and Node.js 24 LTS.

Backend:

```bash
cd backend
uv sync
uv run pytest -m "not slow"
uv run urjanetra seed
uv run urjanetra eval
uv run urjanetra serve
```

`urjanetra seed` builds the simulated 16-week story in `backend/data/` (about four minutes, most of it the daily melting plans; add `--days 3` for a quick check). `urjanetra eval` measures targets R1–R7 on that story and writes [`docs/results/`](docs/results/results.md). `urjanetra serve` starts the API on http://127.0.0.1:8000 (documentation at `/api/docs`).

Frontend:

```bash
cd frontend
npm ci
npm test
npm run dev
```

Copy `.env.example` to `.env` when a task needs one of its settings. Never commit `.env`.
