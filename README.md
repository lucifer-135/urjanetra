# UrjaNetra

UrjaNetra is an AI energy co-pilot for Indian SME factories. It measures energy for each machine and each tonne produced, detects waste and early motor faults, plans melting into cheaper tariff hours, asks a supervisor to approve every change, and verifies each saving only when output and quality hold.

This repository holds the Phase 2 prototype for the Schneider Electric Yuva Yodha Energy Tech Hackathon 2026 (Challenge 04: Smart Manufacturing), built by team NOT_SOMEONE_IMPORTANT, IIT (ISM) Dhanbad.

**All plant data in this prototype is simulated.** No data from a real factory is used.

**Live demo:** https://urjanetra.onrender.com (on a free host: the first visit after 15 quiet minutes takes about a minute to wake the server).

## Repository layout

| Path | Contents |
|---|---|
| `backend/` | Python 3.12 package `urjanetra` (managed with uv) |
| `frontend/` | React, TypeScript and Vite dashboard |
| `deploy/` | Container for the hosted demo, Hugging Face Space card, and the Docker Compose edge demo |
| `render.yaml` | Render Blueprint that runs the hosted demo |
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

The hosted demo is one container. FastAPI serves the API and the built dashboard on port 7860 (or the port in `PORT`), and the story is seeded while the image is built (about five minutes), so the container starts in seconds. Build and run it from the repository root:

```bash
docker build -f deploy/Dockerfile -t urjanetra .
```

```bash
docker run --rm -p 7860:7860 urjanetra
```

Then open http://localhost:7860. Everyone who opens the demo shares one state; "Reset demo" brings back the seeded story at day 66.

The public demo at https://urjanetra.onrender.com runs on Render's free web service, set up by [`render.yaml`](render.yaml). Render builds `deploy/Dockerfile` for each commit on `main` once CI has passed on it; a deploy takes about eight minutes, most of it seeding. A free service sleeps after 15 minutes without visitors. The next visit wakes it in about a minute, and the dashboard says so while it waits. Waking starts the story again at day 66, so decisions made in Live mode do not outlast a sleep.

The hosted story is seeded on Render's build machine, and a few figures differ slightly from the team's local seed and [`docs/results/`](docs/results/results.md): for example 66,993 kWh avoided over the story against 67,007. The likely reason is that the melting planner stops at any plan within 0.5% of the best one. Take screenshots and quoted figures from one source.

`deploy/hf-space/README.md` holds the settings for a Hugging Face Docker Space, which builds the same image. Docker Spaces need a Hugging Face PRO account or an organisation plan.

## WhatsApp alerts (optional)

By default every alert stays in the in-app preview. With the Twilio WhatsApp Sandbox, alerts also reach the team's test phones, and a reply of 1, 2 or 3 from a phone works like the reply buttons in the preview. Messages go out only in Live mode, when the plant runs forward or a reply is applied; seeding and Story mode never send any.

1. In the Twilio console, open the WhatsApp Sandbox and send its "join" message from each test phone. A phone stays joined for 72 hours after its last message.
2. In the sandbox settings, set "When a message comes in" to `https://urjanetra.onrender.com/api/webhooks/twilio`, method POST.
3. On Render, add these environment variables to the `urjanetra` service:

   | Variable | Value |
   |---|---|
   | `URJANETRA_ALERT_CHANNEL` | `twilio` |
   | `TWILIO_ACCOUNT_SID` | The account SID from the Twilio console |
   | `TWILIO_AUTH_TOKEN` | The auth token from the Twilio console |
   | `TWILIO_WHATSAPP_FROM` | The sandbox number, such as `whatsapp:+14155238886` |
   | `ALERT_TEST_RECIPIENTS` | One number per role, such as `supervisor=+919800000001,operator=+919800000002` |
   | `URJANETRA_PUBLIC_URL` | `https://urjanetra.onrender.com` |

Only numbers in `ALERT_TEST_RECIPIENTS` receive messages, and replies from any other number are ignored. A reply answers the newest message waiting for that phone's role; to reject, send `2` followed by the reason. Twilio's signature is checked on every webhook call.

## Edge demo

`docker compose -f deploy/compose.yaml up -d` runs the edge path locally: emulated Modbus meters, the edge gateway with its outbox, the MQTT broker and the backend. [`docs/submission/edge-demo.md`](docs/submission/edge-demo.md) walks through cutting the gateway's link without losing data.
