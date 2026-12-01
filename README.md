# UrjaNetra

UrjaNetra is an AI energy co-pilot for Indian SME factories. It measures energy for each machine and each tonne produced, finds waste and early motor faults, plans melting into cheaper tariff hours, asks a supervisor to approve each change, and counts a saving only when output and quality hold.

<!--This repository holds the Phase 2 prototype for the Schneider Electric Yuva Yodha Energy Tech Hackathon 2026 (Challenge 04: Smart Manufacturing), built by team NOT_SOMEONE_IMPORTANT, IIT (ISM) Dhanbad.-->

**All plant data in this prototype is simulated.** No data from a real factory is used.

**Live demo:** https://urjanetra.onrender.com. It runs on a free host, so the first visit after 15 quiet minutes takes about a minute to wake the server.

![The Overview screen on day 66 of the simulated story](docs/submission/screenshots/01-overview-day66.png)

## Try the demo

The demo opens on day 66 of a 16-week story, with one decision waiting for the supervisor.

1. On the home screen, select "Choose where to start" and pick owner, supervisor or operator.
2. Select "Chapters" in the bar at the bottom to jump through the story. Day 49 has a machine left running, day 88 a power factor fault, and day 112 the final savings.
3. To approve a change or reply to an alert yourself, switch from Story to Live. "Reset demo" brings the story back.

Everyone who opens the demo shares one state.

## What it does

UrjaNetra runs a sense, think, act and verify loop on a simulated induction foundry with two 650 kW furnaces that makes about 240 tonnes of liquid metal a month. The story has four weeks of learning and twelve weeks of improvement.

![The sense, think, act and verify loop](docs/diagrams/loop.png)

- It reads each machine's power every minute and works out energy per tonne of liquid metal for the plant and the furnaces. A baseline model learned in the first four weeks adjusts for tonnes melted, alloy mix, working hours, moulding and weather.
- It finds machines left running, compressed-air leaks, long furnace holding and a falling power factor. A motor health score warns before a bearing reaches its vibration alarm level.
- A solver plans the next day's furnace heats into cheaper Time-of-Day hours, inside the crew, mould-store and demand limits. The plan can be compared under Odisha's and Jammu and Kashmir's tariff hours, and it keeps under a utility's demand-response limit when one is requested.
- It watches the 15-minute maximum demand in kVA and warns before a block passes the target.
- It records each heat's scrap grade and how far the metal was heated above its tapping temperature.
- It checks every change against hard limits, then waits for the supervisor to approve it, reject it with a reason, or decide later.
- Alerts come in English and Hindi. The supervisor and operators can answer by replying 1, 2 or 3, in the in-app preview or on WhatsApp.
- A saving counts only on days when output is at least 98% of plan and the rejection rate is within 1 percentage point of normal. If rejects rise after a change, those days are not counted and UrjaNetra proposes a revert.
- It prints a month of verified savings, a carbon report with kg of CO2 per tonne of good castings for each product, and an energy-efficiency loan pack for the Bureau of Energy Efficiency's ADEETIE scheme.
- It estimates what equipment upgrades and rooftop solar with a battery would save, using the plant's meter data. The prices are team assumptions for a first look.

Each role gets its own screens first. The owner starts with Overview, Savings and Upgrades, the supervisor with Approvals, Melting plan and Energy, and the operator with Alerts, Furnace and Machines. Tapping a technical word such as "adjusted baseline" explains it in plain words.

| Approvals | Verified savings | Hindi alerts |
|---|---|---|
| ![A recommendation waiting for approval](docs/submission/screenshots/02-approvals-day29.png) | ![Savings against the adjusted baseline](docs/submission/screenshots/08-savings-day112.png) | ![Alerts in Hindi](docs/submission/screenshots/09-alerts-hindi-day49.png) |

## Results in simulation

`urjanetra eval` measures seven targets on the story against a counterfactual run of the same plant without any changes. All seven are met. The method and details are in [`docs/results/results.md`](docs/results/results.md).

| Target | Result |
|---|---|
| Baseline accuracy on held-out days | 2.36% CV(RMSE), target at most 10% |
| Waste and fault detection | 0.17 false alerts a week in weeks 5 to 16, target at most 1 |
| Warning before a motor's alarm level | 16 days, target at least 7 |
| Furnace energy in peak hours on planned days | 4.42%, target at most 12% |
| Error of the verified saving | 1.34%, target within 5% |
| Quality guardrail | Drifts after 3 working days, target within 5 |
| Energy per tonne in weeks 13 to 16 | 11.38% below the adjusted baseline, target at least 10% |

These are simulation results. No figure comes from a real plant.

## How it is built

![Solution architecture](docs/diagrams/architecture.png)

| Part | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic, SQLAlchemy, SQLite |
| Models and planning | scikit-learn, pandas, NumPy, PuLP with the CBC solver |
| Dashboard | React, TypeScript, Vite, TanStack Query, Tailwind CSS, Radix UI, Apache ECharts |
| Edge path | pymodbus, paho-mqtt, Eclipse Mosquitto, Docker Compose |
| Hosting | One Docker container on Render |

No paid AI API is used. All models run inside the app.

## Repository layout

| Path | Contents |
|---|---|
| `backend/` | Python package `urjanetra`, managed with uv |
| `frontend/` | The dashboard |
| `deploy/` | Container for the hosted demo, the edge demo's Compose file and a Hugging Face Space card |
| `docs/` | Evaluation results, diagrams, screenshots and submission guides |
| `render.yaml` | Render Blueprint for the hosted demo |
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

`urjanetra seed` builds the simulated 16-week story in `backend/data/` (about four minutes, most of it the daily melting plans; add `--days 3` for a quick check). `urjanetra eval` measures targets R1–R7 on that story and writes [`docs/results/`](docs/results/results.md); the committed report comes from the hosted demo's image (see [Hosted demo](#hosted-demo)). `urjanetra serve` starts the API on http://127.0.0.1:8000 (documentation at `/api/docs`). Each start opens a fresh copy of the story at day 66, so decisions made in Live mode do not survive a restart.

Frontend:

```bash
cd frontend
npm ci
npm run dev
```

The dashboard opens on http://localhost:5173 and sends `/api` calls to the backend on port 8000.

Copy `.env.example` to `.env` when a task needs one of its settings. Never commit `.env`.

## Checks

CI runs these on every push. In `backend/`:

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv run pytest -m "not slow"
```

`uv run pytest` also runs the slow tests. In `frontend/`:

```bash
npm run lint
npm run typecheck
npm test
npm run build
```

The diagrams are drawn by [`docs/diagrams/draw.py`](docs/diagrams/draw.py). After `npm ci` in `frontend/`, rebuild them from the repository root:

```bash
python docs/diagrams/draw.py
node docs/diagrams/export.mjs
```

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

The same seed always gives the same story on the same platform; only the measured solve time changes between runs. [`docs/results/`](docs/results/results.md) comes from the story seeded in this image, the same one Render builds, so the hosted demo shows the same figures. A seed on Windows gives slightly different melting plans, because the Windows and Linux builds of the CBC solver search in a different order, and so slightly different R4, R5 and R7 (for example 11.41% against 11.38% for R7). Take screenshots and quoted figures from the hosted demo or this image. To measure the image's story:

```bash
docker run --rm -v "$PWD/docs/results:/out" urjanetra /opt/venv/bin/urjanetra eval --data /app/data --out /out
```

The submission screenshots in [`docs/submission/screenshots/`](docs/submission/screenshots) come from the hosted demo, taken with Playwright. The script resets the shared demo before and after, and replies to one alert in Live mode in between. Install its browser once, then run it in `frontend/`:

```bash
npx playwright install chromium
```

```bash
npm run screenshots
```

`deploy/hf-space/README.md` holds the settings for a Hugging Face Docker Space, which builds the same image. Hugging Face asks for a PRO account or an organisation plan to host a Docker Space, so the team hosts the demo on Render.

## WhatsApp alerts (optional)

By default every alert stays in the in-app preview. With Meta's WhatsApp Cloud API, alerts also reach the team's test phones, and a reply of 1, 2 or 3 from a phone works like the reply buttons in the preview. Messages go out only in Live mode, when the plant runs forward or a reply is applied; seeding and Story mode never send any. Meta's free tier covers the demo: 1,000 service messages per number each month.

1. In the Meta for Developers dashboard, create an app with the WhatsApp product. Its API Setup page gives a test phone number and that number's Phone number ID. Add each team phone there as a recipient; Meta sends it a code to confirm.
2. Create a permanent access token: in Meta Business settings, add a system user with the `whatsapp_business_messaging` permission and generate a token for the app. The temporary token on the API Setup page expires within a day.
3. Copy the App secret from the app's Basic settings, and choose a verify token (any long random text).
4. On Render, add these environment variables to the `urjanetra` service:

   | Variable | Value |
   |---|---|
   | `URJANETRA_ALERT_CHANNEL` | `whatsapp` |
   | `WHATSAPP_ACCESS_TOKEN` | The permanent access token |
   | `WHATSAPP_PHONE_NUMBER_ID` | The Phone number ID from API Setup |
   | `WHATSAPP_APP_SECRET` | The App secret |
   | `WHATSAPP_VERIFY_TOKEN` | The verify token you chose |
   | `ALERT_TEST_RECIPIENTS` | One number per role, such as `supervisor=+919800000001,operator=+919800000002` |

5. Once the deploy is live, set the app's WhatsApp webhook to callback URL `https://urjanetra.onrender.com/api/webhooks/whatsapp` with the same verify token, and subscribe to the `messages` field.
6. Before a demo, send any message from each test phone to the test number. WhatsApp delivers alerts as free-form messages only within 24 hours of a phone's last message; outside that window Meta refuses them, and the server log says so.

### Through Kapso instead

[Kapso](https://kapso.ai) offers the same Cloud API with a WhatsApp number of its own, so the team does not need Meta's test number. The team's Kapso number is +1 205-859-0312.

1. In the Kapso CLI (`kapso login`), find the number's id: `kapso whatsapp numbers list`.
2. Create a Kapso API key in the Kapso dashboard, and choose a webhook secret (any long random text).
3. Create the number's webhook. Kapso sends a `whatsapp.message.received` event for each incoming message, after it has stored the message, and signs each one with the secret:

   ```bash
   kapso whatsapp webhooks new --phone-number-id <id> --url https://urjanetra.onrender.com/api/webhooks/kapso --kind kapso --event whatsapp.message.received --payload-version v2 --no-buffer-enabled --secret-key <secret> --active
   ```

4. On Render, set `URJANETRA_ALERT_CHANNEL` to `kapso`, and add `KAPSO_API_KEY`, `KAPSO_PHONE_NUMBER_ID`, `KAPSO_WEBHOOK_SECRET` and `ALERT_TEST_RECIPIENTS`. The `WHATSAPP_*` variables are not needed.
5. Before a demo, send any message from each test phone to the Kapso number. The 24-hour window applies here too.

Only numbers in `ALERT_TEST_RECIPIENTS` receive messages, and messages from any other number are ignored. A reply answers the newest message waiting for that phone's role, and the outcome comes back as a message; to reject, send `2` followed by the reason. Every webhook call must carry its sender's signature: Meta's, made with the App secret, or Kapso's, made with the webhook secret.

## Edge demo

`docker compose -f deploy/compose.yaml up -d` runs the edge path locally: emulated Modbus meters, the edge gateway with its outbox, the MQTT broker and the backend. [`docs/submission/edge-demo.md`](docs/submission/edge-demo.md) walks through cutting the gateway's link without losing data. The story is seeded into a Docker volume on the first start. After an update that changes the stored data, remove the old story with `docker compose -f deploy/compose.yaml down -v` before starting again.
