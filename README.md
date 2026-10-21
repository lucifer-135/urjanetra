# UrjaNetra

UrjaNetra is an AI energy co-pilot for Indian SME factories. It measures energy for each machine and each tonne produced, detects waste and early motor faults, plans melting into cheaper tariff hours, asks a supervisor to approve every change, and verifies each saving only when output and quality hold.

This repository holds the Phase 2 prototype for the Schneider Electric Yuva Yodha Energy Tech Hackathon 2026 (Challenge 04: Smart Manufacturing), built by team NOT_SOMEONE_IMPORTANT, IIT (ISM) Dhanbad.

**All plant data in this prototype is simulated.** No data from a real factory is used.

## Documents

| Document | Contents |
|---|---|
| [PRD.md](PRD.md) | What the prototype must do, for whom, and how success is measured |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Components, approved tech stack, data model and API |
| [DECISIONS.md](DECISIONS.md) | Technical decisions and the reasons for them |
| [DESIGN.md](DESIGN.md) | Visual design, screens and interface text |
| [PLAN.md](PLAN.md) | Implementation tasks in build order |
| [CLAUDE.md](CLAUDE.md) | Working rules for contributors and coding assistants |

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
uv run pytest
uv run urjanetra --version
```

Frontend:

```bash
cd frontend
npm ci
npm test
npm run dev
```

Copy `.env.example` to `.env` when a task needs one of its settings. Never commit `.env`.
