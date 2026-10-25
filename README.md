# UrjaNetra

UrjaNetra is an AI energy co-pilot for Indian SME factories. It measures energy for each machine and each tonne produced, detects waste and early motor faults, plans melting into cheaper tariff hours, asks a supervisor to approve every change, and verifies each saving only when output and quality hold.

This repository holds the Phase 2 prototype for the Schneider Electric Yuva Yodha Energy Tech Hackathon 2026 (Challenge 04: Smart Manufacturing), built by team NOT_SOMEONE_IMPORTANT, IIT (ISM) Dhanbad.

**All plant data in this prototype is simulated.** No data from a real factory is used.

## Repository layout

| Path | Contents |
|---|---|
| `backend/` | Python 3.12 package `urjanetra` (managed with uv) |
| `frontend/` | React, TypeScript and Vite dashboard |
| `deploy/` | Container for the hosted demo, Hugging Face Space card, and the Docker Compose edge demo |
| `docs/` | Evaluation results and submission guides |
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

`urjanetra seed` builds the simulated 16-week story in `backend/data/` (about four minutes, most of it the daily melting plans; add `--days 3` for a quick check). `urjanetra eval` measures targets R1–R7 on that story and writes [`docs/results/`](docs/results/results.md). `urjanetra serve` starts the API on http://127.0.0.1:8000 (documentation at `/api/docs`). Each start opens a fresh copy of the story at day 66, so decisions made in Live mode do not survive a restart.

Frontend:

```bash
cd frontend
npm ci
npm test
npm run dev
```

Copy `.env.example` to `.env` when a task needs one of its settings. Never commit `.env`.

## Hosted demo

The hosted demo is one container. FastAPI serves the API and the built dashboard on port 7860, and the story is seeded while the image is built (about five minutes), so the container starts in seconds. Build and run it from the repository root:

```bash
docker build -f deploy/Dockerfile -t urjanetra .
```

```bash
docker run --rm -p 7860:7860 urjanetra
```

Then open http://localhost:7860. Everyone who opens the demo shares one state; "Reset demo" brings back the seeded story at day 66.

The Hugging Face Space (Docker SDK) builds the same image. The Space repository holds `deploy/hf-space/README.md` as its `README.md` (the Space settings), `deploy/Dockerfile` as its `Dockerfile`, `.dockerignore`, `backend/` and `frontend/`.

## Edge demo

`docker compose -f deploy/compose.yaml up -d` runs the edge path locally: emulated Modbus meters, the edge gateway with its outbox, the MQTT broker and the backend. [`docs/submission/edge-demo.md`](docs/submission/edge-demo.md) walks through cutting the gateway's link without losing data.
