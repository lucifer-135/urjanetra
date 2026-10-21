# Architecture: UrjaNetra Phase 2 prototype

This document explains how the prototype is built: the components, the approved tech stack, how data moves from the simulated plant to a verified saving, and how the prototype maps to a real deployment. Requirements live in `PRD.md`. The reasons behind each choice live in `DECISIONS.md` (referenced as D01, D02 and so on).

## 1. Principles

1. **One loop, one code path.** Simulated data enters through the same ingestion service that a real edge gateway would use. Everything after ingestion is production-shaped code.
2. **Deterministic and checkable.** The simulator is seeded, so every result can be reproduced. The simulator also keeps an answer key that the evaluation uses and the models never see (D02).
3. **People decide, code checks.** AI and rules propose changes. Code checks hard constraints. A supervisor approves every process change. Nothing touches furnace power, pouring or process settings automatically (D12).
4. **Every decision is an event.** Approvals, rejections, operator actions and guardrail results are appended to one event log. Current status is read from that log, so the audit trail cannot disagree with the screen (D13).
5. **Small and boring where possible.** One backend process, one SQLite file, one container. Complexity is spent on the energy logic, not on infrastructure.

## 2. How the eight deck stages map to the prototype

Deck slide 6 describes eight stages. Each stage maps to real code in the prototype.

| Deck stage | Prototype component | Module | Section |
|---|---|---|---|
| 1. Factory and machines | Plant simulator for Demo Foundry A | `sim/` | 6.1 |
| 2. Sensors and existing data | Simulated meters, motor tags and production log (emulated Modbus meters in P1) | `sim/`, `edge/` | 6.1, 6.2 |
| 3. Data acquisition (edge) | Edge gateway with outbox and local alarms (P1); in-process ingestion for the hosted demo | `edge/`, `ingest/` | 6.2, 6.3 |
| 4. Processing and analytics | Rollups and KPI engine: SEC, cost per tariff slot, CO₂ | `ingest/`, `analytics/kpis.py` | 6.3, 6.5 |
| 5. AI and intelligence | Baseline models, waste rules, anomaly detection, machine health | `analytics/` | 6.6–6.8 |
| 6. Optimisation and advice | Melting scheduler and recommendation engine | `analytics/scheduler.py`, `workflow/` | 6.9, 6.10 |
| 7. Operator and control layer | Constraint check, approvals, alerts, dashboard | `workflow/`, `api/`, `frontend/` | 6.10–6.14 |
| 8. Measured results | M&V, guardrails and the event log, fed back to stage 4 | `analytics/mv.py`, `workflow/events.py` | 6.12 |

## 3. Runtime view

```mermaid
flowchart LR
  subgraph PLANT["Stages 1-2: factory and sensors (simulated)"]
    SIM["Plant simulator<br/>Demo Foundry A"]
  end

  subgraph EDGE["Stage 3: data acquisition (P1, local only)"]
    MB["Emulated Modbus TCP meters"]
    GW["Edge gateway<br/>outbox and local alarms"]
    MQ[("MQTT broker")]
  end

  subgraph APP["Backend: one FastAPI process"]
    CLK["Sim clock and<br/>scenario runner"]
    ING["Ingestion and rollups"]
    DB[("SQLite store")]
    KPI["Stage 4: KPIs<br/>SEC, cost per tariff slot, CO₂"]
    MOD["Stage 5: models<br/>baseline, waste rules,<br/>anomaly, machine health"]
    ADV["Stage 6: advice<br/>recommendations,<br/>melting scheduler"]
    WF["Stage 7: workflow<br/>constraint check, approvals,<br/>alerts, event log"]
    MV["Stage 8: verification<br/>M&V and guardrails"]
    API["REST API"]
  end

  subgraph PEOPLE["People"]
    UI["Web dashboard<br/>owner and supervisor"]
    CHAT["Alert preview and<br/>WhatsApp sandbox (P1)"]
  end

  CLK --> SIM
  SIM -->|"in-process (hosted demo)"| ING
  SIM -.-> MB -.-> GW -.-> MQ -.-> ING
  ING --> DB
  DB --> KPI --> MOD --> ADV --> WF
  WF --> MV
  MV -->|"re-measure loop"| KPI
  WF -->|"approved actions change plant behaviour"| SIM
  DB <--> API
  API <--> UI
  API <--> CHAT
```

Solid lines run in every mode. Dotted lines are the P1 edge path, which runs only in the local Docker Compose setup (section 11).

## 4. The closed loop in time

```mermaid
sequenceDiagram
  autonumber
  participant P as Plant (simulator)
  participant I as Ingestion and KPIs
  participant M as Models and rules
  participant R as Recommender and constraint check
  participant S as Supervisor
  participant O as Operator
  participant V as M&V and guardrails
  P->>I: 1-minute readings, heats, shift production
  I->>M: shift KPIs and 15-minute features
  M->>R: waste event with kWh per day, ₹ per day, confidence
  R->>R: check hard constraints and approval level
  R->>S: recommendation (dashboard and WhatsApp)
  S->>R: Approve, Reject with reason, or Decide later
  R->>O: work instruction (WhatsApp)
  O->>R: Done, with time stamp
  R->>P: action takes effect from the next window
  P->>I: new readings
  I->>V: reporting-period data
  V->>V: adjusted baseline minus actual, output and rejects check
  V-->>S: Holds (saving counted) or Drifts (revert proposed)
```

## 5. Tech stack (approved)

This is the approved stack for `CLAUDE.md` rule 4. Exact versions are pinned by `backend/uv.lock` and `frontend/package-lock.json` when Task 1 creates them. Any new dependency needs team approval first.

| Layer | Choice | Why, in short | Decision |
|---|---|---|---|
| Backend language | Python 3.12 (installed and pinned by uv) | Same language as the ML and optimisation libraries | D05 |
| API | FastAPI, Uvicorn, Pydantic v2, pydantic-settings | Typed request models and automatic OpenAPI | D05 |
| Storage | SQLite (WAL mode) through SQLAlchemy 2.0 Core | One file, no server, fast enough for 1.3 million rows | D06 |
| Data and ML | pandas, NumPy, scikit-learn (LinearRegression, IsolationForest) | Explainable classical methods | D07 |
| Optimisation | PuLP with the bundled CBC solver | Open-source mixed-integer programming with no licence | D07 |
| Config | PyYAML with Pydantic validation | Plant, tariff and scenario files that people can read | D02 |
| Backend tooling | uv, pytest, ruff (lint and format), mypy (strict for `src/`) | Fast, conventional checks | D22 |
| Frontend | React 19, TypeScript 5 (strict), Vite, React Router 7, TanStack Query 5 | Conventional and well supported | D17 |
| Styling | Tailwind CSS 4 with the tokens in `DESIGN.md` | Tokens in one place | D18 |
| Charts | Apache ECharts (canvas renderer) through a small `useChart` hook | Handles large time series and tariff-band overlays | D18 |
| UI primitives and icons | Radix UI (Dialog, Tabs, Tooltip), lucide-react | Accessible widgets without a full component kit | D18 |
| Fonts | Fontsource packages for Sora, DM Sans and Noto Sans Devanagari | Self-hosted, so the demo works without external font servers | D18 |
| API contract | openapi-typescript (dev dependency) | Frontend types generated from the backend schema | D19 |
| Frontend tooling | npm, ESLint (typescript-eslint, react-hooks), Prettier, Vitest, Testing Library, jsdom | Conventional checks | D22 |
| Edge path (P1) | pymodbus, paho-mqtt, Eclipse Mosquitto (Docker image) | Real industrial protocols, run locally | D21 |
| WhatsApp (P1) | Twilio Python SDK with the WhatsApp Sandbox | Simple sending and webhook signature checks | D16 |
| Screenshots and smoke test (P1) | Playwright | Repeatable screenshots for the submission | D22 |
| Packaging and hosting | Docker (multi-stage), Hugging Face Spaces (Docker SDK) | One public URL, free tier | D20 |
| Source control and CI | GitHub, GitHub Actions | Free for public repositories | D22 |
| Diagrams | Mermaid in Markdown, exported with mermaid-cli through `npx` | Diagrams live next to the text | D22 |

## 6. Components

All backend modules live under `backend/src/urjanetra/`. Configuration files live under `backend/src/urjanetra/config/`.

### 6.1 Plant simulator (`sim/`)

The simulator stands in for the factory, its meters and its production log.

- **Inputs:** `plant.yaml`, `tariff.yaml`, `scenario_demo.yaml`, the seed, and the plant behaviour in effect (built from approved actions and active events).
- **Outputs for each time window:** an `IngestBatch` with 1-minute power readings for `INC`, `F1`, `F2`, `AIR`, `SAND`, `FETT` and `PUMP`; 10-minute vibration and temperature for motors `M-AIR`, `M-SAND` and `M-PUMP`; completed heats; shift production rows. It also returns answer-key labels, which are written only to `truth_label`.
- **Day plan:** at the start of each day the simulator fixes production (tonnes, SG iron share, working day or not), splits it into heats according to the charging practice, and schedules the heats using either the habit pattern or the approved melting plan.
- **Furnace model:** heat energy = charge × melting energy per tonne (by alloy, with a factor for charge preparation) + holding power × holding time + extra power while the lid is open + a fixed loss per heat. The 1-minute profile runs at rated power while melting and at holding power while holding.
- **Auxiliary loads:** each load follows a simple state model (production, break, non-working day). Losses L1–L5 appear as explicit components, for example leak power on the compressor and no-load power on idle motors, so their true size is known.
- **Motor tags:** vibration and temperature depend on running state, load, ambient temperature and wear (events E2 and E3).
- **Weather:** a seasonal daily ambient temperature for January to April with a daily cycle. It changes pump and compressor energy slightly, which is why the baseline model needs a temperature term.
- **Behaviour switches:** `sim/effects.py` turns the set of active actions and events into simulator parameters. This is the only place where an action changes the plant.

### 6.2 Edge gateway (`edge/`, P1)

- `edge/modbus_meter.py` runs a pymodbus TCP server for each emulated meter. The simulator writes register values every simulated minute. The register map lives in `config/meter_map.yaml` and is modelled on a PowerLogic PM5000-class meter; the addresses must be checked against the vendor's register list before anyone claims compatibility.
- `edge/gateway.py` polls each meter, converts registers to readings, stores them in a local SQLite outbox, runs local alarm rules (for example "compressor loaded during a break"), and publishes batches to the MQTT topic `urjanetra/{plant_id}/{gateway_id}/readings` with QoS 1. A batch leaves the outbox only after the broker acknowledges it, and batches are sent oldest first after a reconnect.
- `ingest/mqtt_subscriber.py` runs inside the backend when `MQTT_URL` is set and passes each batch to the ingestion service.

### 6.3 Ingestion and store (`ingest/`, `store/`)

- `ingest/service.py` provides `ingest(conn, batch) -> IngestResult`. It validates readings (known channel, minute-aligned timestamp, non-negative power), inserts with `ON CONFLICT DO NOTHING` so that repeated batches are harmless, and computes the derived `MISC` channel as `INC` minus the metered loads.
- `ingest/rollup.py` builds 15-minute intervals tagged with their tariff slot, shift energy by load group and tariff slot, and shift production totals.
- `store/` defines the schema with SQLAlchemy Core tables and opens SQLite in WAL mode with foreign keys on.

### 6.4 Runtime: clock, modes and pipeline (`runtime/`)

- **Sim clock.** `sim_state` holds the current simulated time, the mode and the branch point.
- **Windows.** The pipeline processes data in windows: 60 minutes while seeding and 15 minutes in Live mode. After each window it runs the waste rules and the anomaly detector. Every working day at 18:00 it runs the melting scheduler for the next working day. At 23:59 it runs machine health, M&V and guardrails.
- **Behaviour for the next window** comes from the actions in effect at the window start (read from the event log) and from active scripted events. A decision therefore takes effect from the next window, which is at most 60 minutes later while seeding.
- **Story mode** (default on the hosted demo) reads a precomputed 112-day run. Moving the clock changes only `as_of`; every query returns data and statuses as they were at that time.
- **Live mode** branches from the current time: rows and events after that time are deleted, and stepping forward simulates new windows using the decisions people make.
- **Seeding.** `urjanetra seed` writes `data/story.sqlite` (the full story with scripted decisions from `runtime/autopilot.py`) and `data/counterfactual.sqlite` (the same plant without events or decisions). At startup and on reset, the server copies `story.sqlite` to `runtime.sqlite`.

### 6.5 KPI engine (`analytics/kpis.py`)

- Plant SEC, furnace SEC and energy per good tonne for each shift, day and week. `sec(kwh, tonnes)` returns `None` when tonnes is zero, and the interface shows "No production".
- kWh by load group (`furnace`, `air`, `sand_fettling`, `pumps`, `lighting_misc`) and by tariff slot, ₹ cost per slot, kg CO₂ (kWh × 0.727), output, rejection rate, and the share of furnace energy in peak hours.

### 6.6 Baseline model (`analytics/baseline.py`)

- One ordinary least-squares model for each load group, fitted with scikit-learn on all shifts in days 1–28 (including non-working shifts). The plant baseline is the sum of the group models.
- Features for each group:

| Group | Features |
|---|---|
| `furnace` | liquid metal tonnes in the shift, SG iron share |
| `air`, `sand_fettling`, `lighting_misc` | working shift (0 or 1), moulding tonnes (daily tonnes ÷ 3 on working shifts), ambient temperature |
| `pumps` | working shift (0 or 1), ambient temperature |

- Fit statistics: R², CV(RMSE) and NMBE at shift and day level. The model is frozen at the end of day 28 and stored in `baseline_model` with its coefficients and statistics.
- For each shift, the energy performance index is actual kWh ÷ expected kWh.

### 6.7 Waste detection (`analytics/rules.py`, `analytics/anomaly.py`)

Engineering rules find known losses. The anomaly detector finds unusual loads that no rule describes. Rule references are learned from days 1–28 by `learn_references()`.

| Rule | Condition | Runs | Output |
|---|---|---|---|
| W-AIR-BREAK | Compressor loaded during a break or a non-working day for more than 15 minutes | From day 1 (basic alarm, Inform level during learning) | Operator alert, kWh and ₹ wasted |
| W-AIR-LEAK | Leak share (compressor power in idle windows ÷ power in production windows) above 15%, or a step rise in idle power | Daily, from day 29 | Leak repair recommendation |
| W-HOLD | Heat holding time above the plant's best-quartile time plus 5 minutes | Per heat, from day 29 | Shift summary with kWh lost |
| W-LID | Holding power more than 30 kW above the lid-closed reference for over 5 minutes | Per heat, from day 29 | Lid discipline recommendation |
| W-PART | Heat charge below 95% of crucible capacity | Per heat, from day 29 | Full-heat recommendation |
| W-PEAK | Share of furnace energy in peak hours above 15% over the last 7 working days | Daily, from day 29 | Melting plan recommendation |
| W-IDLE | Sand plant or fettling above its no-load threshold with no production for over 10 minutes | From day 1 (basic alarm during learning) | Operator alert or idle switch-off recommendation |
| W-PUMP | Cooling pumps at full power while both furnaces have been off for over 60 minutes | Daily, from day 29 | Pump staggering recommendation |
| W-LIGHT | Lighting and misc load in daylight hours above 80% of its night level | Daily, from day 29 | Daylight lighting recommendation |

- **Anomaly detector:** one scikit-learn `IsolationForest` per channel, trained on 15-minute features from days 1–28 (mean, maximum and standard deviation of power, hour of day as sine and cosine, working shift, break, and furnace-on minutes). A slot is Medium when its score is below the 1st percentile of training scores and High below the 0.2nd percentile. Two or more consecutive anomalous slots create an "Unusual load" event.
- Each event stores its start time, detection time, channel, estimated kWh and ₹ per day, confidence and the evidence (the data window and the rule values).

### 6.8 Machine health (`analytics/health.py`)

- **Healthy reference:** for each motor, the median and the scaled median absolute deviation (MAD × 1.4826) of vibration, temperature above ambient, and motor power while running, over days 1–28.
- **Daily score:** robust z = (daily median − reference median) ÷ scaled MAD for each feature; combined z is the largest of the three. Health = 100 when z ≤ 2, 0 when z ≥ 10, and linear in between.
- **States:** Learning (days 1–28), Healthy (80–100), Watch (60–79), Warning (below 60, or 14 days or fewer to the alarm level), Alarm (vibration at or above the alarm level).
- **Days to alarm:** a least-squares line through the last 7 daily vibration medians. If the slope is positive, days = (alarm level − latest value) ÷ slope. Otherwise the screen says "Not rising".
- **Levels:** warning 2.8 mm/s and alarm 4.5 mm/s RMS by default, based on the ISO 10816-3 zones for group 2 machines on rigid foundations. These are configurable per motor and must be confirmed for each machine.

### 6.9 Melting scheduler (`analytics/scheduler.py`)

The scheduler produces a plan for people to approve. It never controls a furnace.

- **Time grid:** 96 slots of 15 minutes for one working day (00:00–24:00 plant time).
- **Decision variables:** `x[h, f, t] = 1` when heat `h` starts on furnace `f` in slot `t`; the mould store level `s[t]` in tonnes.
- **Heat profile:** melting at rated power (650 kW) for the melting slots, then holding at holding power (150 kW) for the holding slots under the current target. Durations come from the practice in effect.
- **Constraints:**
  1. Every heat starts exactly once and finishes by 24:00.
  2. A furnace runs at most one heat at a time.
  3. Furnace power plus the auxiliary forecast stays at or below the demand limit (1,187 kW) in every slot. The forecast is the average auxiliary power per slot over the last 7 working days.
  4. Mould store: `s[t] = s[t-1] + moulding rate − tonnes tapped in slot t`, with `0 ≤ s[t] ≤ 3.0 t` and the day ending at its starting level. Metal is never tapped without moulds, and moulds never overflow the store.
  5. Heats starting in each shift stay within the crew limit (5 in shift A, 5 in shift B, 3 in shift C).
- **Objective:** minimise the sum over slots of tariff price × furnace kWh.
- **Solver:** CBC through PuLP with a 20-second time limit and a 0.5% optimality gap. If the time limit is reached, the best plan found is returned and marked "not proven optimal".
- **Infeasibility:** the scheduler solves again with each constraint group relaxed in turn and reports the groups whose relaxation makes a plan possible, for example "the demand limit".
- **Output:** heat start times and furnaces, cost compared with the habit pattern, peak, solar and normal shares, the margin left on each limit, and the solver status.

### 6.10 Recommendations, constraint check and approvals (`workflow/`)

- **Catalogue:** `config/actions.yaml` defines actions A1–A11: code, title and message templates, default approval level, what the action touches (`non_critical_load`, `furnace_practice`, `furnace_power`, `pouring`, `process_settings`, `schedule`, `maintenance`, `utility_interlock`) and which constraint checks apply. Loading fails if an action that touches `furnace_power`, `pouring` or `process_settings` has the `auto` level.
- **Recommender:** turns waste events, machine-health warnings, scheduler plans and guardrail drifts into recommendations. It keeps at most one open recommendation per action and target, so repeated detections update the evidence instead of creating duplicates.
- **Constraint check:** four pure functions, matching deck slide 8:
  1. `chemistry_and_tap_temperature`: the action must not change heat chemistry or lower the tapping temperature below specification.
  2. `due_dates_and_shift_plan`: schedule changes must meet daily tonnage within crew limits.
  3. `demand_limit_and_capacity`: no slot may exceed the demand limit or furnace capacity.
  4. `safety_interlocks`: the action must never switch off all cooling pumps while a furnace is hot or has run in the last 60 minutes, and must never bypass an interlock.
  A failed check marks the recommendation `blocked` with the reason, and nothing is sent.
- **Status model:**

| From | Event | To |
|---|---|---|
| new | constraint check passes | `proposed` (or `informed` for Inform-level items) |
| new | constraint check fails | `blocked` |
| `proposed` | supervisor approves | `approved` |
| `proposed` | supervisor rejects with a reason | `rejected` |
| `proposed` | supervisor chooses Decide later | `deferred`, back to `proposed` at the next shift start |
| `approved` | operator marks the work done | `in_effect` |
| Auto-level rule, approved once | each trigger | `in_effect` for that trigger, and the operator can override |
| `in_effect` | guardrail returns Holds after checking | `verified` |
| `in_effect` | guardrail returns Drifts | `drifting` |
| `drifting` | revert (A11) approved and done | `reverted` |

  Any other transition returns HTTP 409.
- **Event log:** `workflow/events.py` appends every status change with simulated time, wall-clock time, role, name, reason and payload. The status of a recommendation at time `t` is the latest status event at or before `t`.

### 6.11 Alerts (`workflow/alerts.py`)

- **Alert types:** `basic_alarm_info`, `recommendation_for_approval`, `plan_for_approval`, `work_instruction`, `left_running`, `machine_health_warning` and `guardrail_drift`.
- **Templates:** `config/alerts/en.yaml` and `config/alerts/hi.yaml` use the same keys and placeholders. A test fails if a key or placeholder is missing in either language. Numbers are formatted in Indian style before rendering.
- **Language scope:** Hindi is used only for alert message bodies. API error messages, dashboard text, reports and logs are English only.
- **Channels:** an `AlertChannel` protocol with `MockChannel` (stores the message for the in-app preview; the default) and `TwilioChannel` (P1, sends to registered sandbox numbers).
- **Replies:** approval messages use 1 = Approve, 2 = Reject, 3 = Decide later. Operator messages use 1 = Done, 2 = Cannot do it now, 3 = Need help. A reply to an alert whose recommendation is already decided gets a polite "already decided" response and changes nothing. A "2" on an approval message asks for a reason before the rejection is recorded.

### 6.12 Verification (M&V) and guardrails (`analytics/mv.py`)

- **Daily avoided energy** for each group = adjusted baseline − actual. The plant value is the sum of the groups.
- **Money:** the baseline price for each group is its average ₹/kWh over days 1–28. Energy saving (₹) = avoided kWh × baseline price. Time-of-Day saving (₹) = actual kWh × baseline price − actual cost. Their sum equals adjusted-baseline cost minus actual cost.
- **CO₂ avoided** = avoided kWh × 0.727 kg.
- **Guardrails** for each day use the last 5 working days: output must be at least 98% of the production plan, and the rejection rate must be at most the days 1–28 average plus 1.0 percentage point. If any change took effect in the last 3 working days, the state is Checking.
- **Counting:** Holds days are counted. Checking days are counted once the check that ends their window returns Holds; if it returns Drifts, they stay uncounted. Drifts days are never counted.
- **Revert proposal:** on Drifts, the system lists the actions that took effect in the previous 7 days and proposes A11 for the most recent action that touches furnace practice or process settings.

### 6.13 API (`api/`)

- `api/app.py` provides `create_app(settings)`. It mounts the routers under `/api`, serves the built frontend from `frontend/dist` at `/`, and publishes OpenAPI at `/api/openapi.json` with docs at `/api/docs`.
- GET endpoints answer "as of" the sim clock by default. An optional `as_of` parameter lets a screen preview another time.
- Errors: 404 for an unknown id, 409 for a status change that is not allowed, 422 for invalid input (from Pydantic). Error bodies have a plain-language `message`.

### 6.14 Web dashboard (`frontend/`)

- React Router routes: `/` Overview, `/energy`, `/furnace`, `/approvals`, `/melting-plan`, `/machines`, `/savings` and `/alerts`.
- TanStack Query fetches data. The simulated time is part of every query key, so moving the clock refetches every screen. In Live mode the app polls `/api/sim` every 5 seconds.
- `src/api/schema.d.ts` is generated from the backend OpenAPI by `npm run api:types`; the typed client lives in `src/api/client.ts`.
- Chart options are built by pure functions in `src/charts/options/`, which can be unit-tested without a browser. `src/charts/useChart.ts` mounts ECharts and disposes it on unmount.
- Visual design, components and copy follow `DESIGN.md`.

### 6.15 Evaluation (`eval/`)

`urjanetra eval` reads `story.sqlite`, `counterfactual.sqlite` and the answer key, computes targets R1–R7 (`PRD.md` section 9), and writes `docs/results/results.md` and `docs/results/results.json` with the seed, scenario and code version. It is the only module, apart from the simulator, that may read `truth_label`.

## 7. Data model

All timestamps are Unix seconds in UTC. Tables beginning with `truth_` are the answer key.

| Table | Key columns | Notes |
|---|---|---|
| `plant` | `id`, `name`, `timezone`, `config_json` | One row: Demo Foundry A |
| `channel` | `id`, `code`, `name`, `group_code`, `rated_kw`, `is_derived` | `INC`, `F1`, `F2`, `AIR`, `SAND`, `FETT`, `PUMP`, `MISC` |
| `motor` | `id`, `channel_id`, `name`, `warn_mm_s`, `alarm_mm_s` | `M-AIR`, `M-SAND`, `M-PUMP` |
| `reading_1min` | `channel_id`, `ts`, `kw` | Primary key (`channel_id`, `ts`), `WITHOUT ROWID`; about 1.3 million rows for 112 days |
| `interval_15min` | `channel_id`, `ts_start`, `kwh`, `kw_avg`, `kw_max`, `tariff_slot` | Rollup used for ToD, demand and charts |
| `motor_reading` | `motor_id`, `ts`, `vib_mm_s`, `temp_c` | 10-minute motor tags |
| `heat` | `id`, `furnace_code`, `alloy`, `charge_t`, `liquid_t`, `start_ts`, `tap_ts`, `hold_min`, `lid_open_min`, `kwh`, `tap_temp_c` | One row per heat |
| `shift_production` | `date`, `shift`, `liquid_t`, `planned_t`, `good_castings_t`, `rejected_t`, `sg_share`, `ambient_c` | Shift C belongs to the date it starts. Ambient temperature is the shift average from the gateway's temperature sensor (simulated). |
| `shift_energy` | `date`, `shift`, `group_code`, `kwh`, `peak_kwh`, `solar_kwh`, `normal_kwh`, `cost_inr` | Basis for SEC, cost and the baseline |
| `baseline_model` | `id`, `group_code`, `trained_from`, `trained_to`, `coef_json`, `stats_json` | Frozen at the end of day 28 |
| `waste_event` | `id`, `rule_code`, `channel_id`, `start_ts`, `detected_ts`, `end_ts`, `kwh_per_day`, `inr_per_day`, `confidence`, `evidence_json` | Rules and anomaly events |
| `motor_health` | `motor_id`, `date`, `health_score`, `state`, `days_to_alarm`, `evidence_json` | Daily |
| `recommendation` | `id`, `action_code`, `target`, `source_type`, `source_id`, `approval_level`, `expected_kwh_per_day`, `expected_inr_per_day`, `constraint_report_json`, `created_ts` | Status is read from `event_log` |
| `schedule_plan` | `id`, `plan_date`, `solver_status`, `habit_cost_inr`, `plan_cost_inr`, `peak_share`, `solar_share`, `margins_json`, `plan_json` | Each plan is approved through an A6 recommendation |
| `alert` | `id`, `type`, `recommendation_id`, `waste_event_id`, `recipient_role`, `language`, `channel`, `body`, `sent_ts`, `reply_code`, `reply_ts` | One row per message per language sent |
| `mv_day` | `date`, `group_code`, `adjusted_baseline_kwh`, `actual_kwh`, `avoided_kwh`, `energy_saving_inr`, `tod_saving_inr`, `kg_co2_avoided`, `counted` | Daily verification |
| `guardrail_day` | `date`, `output_ratio`, `reject_rate`, `reject_reference`, `state`, `reasons_json` | Checking, Holds or Drifts |
| `event_log` | `id`, `ts_sim`, `ts_wall`, `entity_type`, `entity_id`, `event_type`, `actor_role`, `actor_name`, `payload_json`, `prev_hash`, `hash` | Append-only; hash chain added in F18 (P1) |
| `sim_state` | `key`, `value` | Clock, mode, scenario, seed, branch point |
| `truth_label` | `id`, `kind`, `code`, `channel_code`, `start_ts`, `end_ts`, `true_kwh`, `detail_json` | Answer key; read only by `sim/` and `eval/` |

## 8. API

| Method and path | Purpose |
|---|---|
| `GET /api/health` | Liveness check |
| `GET /api/sim` | Mode, simulated time, day, week, phase and chapters |
| `POST /api/sim/seek` | Story mode: move the clock to a day or time |
| `POST /api/sim/step` | Live mode: simulate forward by minutes or days |
| `POST /api/sim/mode` | Switch between Story and Live (Live branches at the current time) |
| `POST /api/sim/reset` | Restore the seeded story |
| `GET /api/plant` | Plant, channels, motors, tariff and shifts |
| `GET /api/energy/series` | Power or energy by channel, at 1-minute, 15-minute, hourly or daily resolution |
| `GET /api/kpis/shifts` | Shift KPIs for a date range |
| `GET /api/kpis/summary` | Today, this week and this month |
| `GET /api/heats` | Heats for a date range |
| `GET /api/events` | Waste and anomaly events |
| `GET /api/recommendations` | Recommendations with their current status |
| `GET /api/recommendations/{rec_id}` | Detail: evidence, constraint report and history |
| `POST /api/recommendations/{rec_id}/decision` | Approve, reject (with reason) or decide later |
| `POST /api/recommendations/{rec_id}/done` | Operator marks the work done |
| `GET /api/schedule/{date}` | Melting plan compared with the habit pattern |
| `POST /api/schedule/{date}/optimise` | Live mode: compute a new plan |
| `GET /api/machines` | Health for each motor |
| `GET /api/machines/{motor_id}/series` | Vibration, temperature and power series |
| `GET /api/mv/summary` | Verified savings, guardrail state and model quality |
| `GET /api/mv/days` | Daily verification rows |
| `GET /api/alerts` | Alert log |
| `POST /api/alerts/{alert_id}/reply` | Reply 1, 2 or 3 from the preview (or the Twilio webhook) |
| `GET /api/audit` | Event log for an entity |
| `POST /api/ingest` | Edge gateway batches, with a bearer token (P1) |
| `POST /api/webhooks/twilio` | Incoming WhatsApp replies, with signature check (P1) |
| `GET /api/export/{report}.csv` | CSV export (P1) |

## 9. Time, randomness and the answer key

- **Time zones.** Timestamps are stored as UTC Unix seconds. Shifts, breaks, tariff slots and display use plant time, `Asia/Kolkata` (UTC+05:30, no daylight saving). Shift C (22:00–06:00) belongs to the date on which it starts.
- **Common random numbers.** Each random stream uses its own generator, `numpy.random.default_rng([seed, day_index, STREAM_ID])`, with separate streams for production, weather, heat practice, meter noise per channel and events. Decisions never draw from a shared stream. The story run and the counterfactual run therefore see the same production plan, weather and meter noise, and the difference between them is the true effect of the decisions.
- **Answer key isolation.** Only `sim/` writes `truth_label` and only `eval/` reads it. A test scans `analytics/`, `workflow/`, `runtime/` and `api/` for the text `truth_` and fails if it appears.

## 10. Repository layout

```text
/                          repository root (this folder)
├── CLAUDE.md  PRD.md  ARCHITECTURE.md  DECISIONS.md  PLAN.md  DESIGN.md  README.md
├── backend/
│   ├── pyproject.toml  uv.lock
│   ├── src/urjanetra/
│   │   ├── config/        plant.yaml, tariff.yaml, scenario_demo.yaml, actions.yaml, alerts/{en,hi}.yaml, meter_map.yaml
│   │   ├── domain/        shared types, time and tariff helpers, config loading
│   │   ├── sim/           production, heats, furnace, aux loads, motors, scenario, effects, engine
│   │   ├── edge/          emulated Modbus meters, gateway, outbox (P1)
│   │   ├── store/         schema and database connection
│   │   ├── ingest/        ingestion service, rollups, MQTT subscriber (P1)
│   │   ├── runtime/       clock, pipeline, story and live modes, autopilot
│   │   ├── analytics/     kpis, baseline, rules, anomaly, health, scheduler, mv, carbon
│   │   ├── workflow/      catalogue, constraints, recommend, decisions, events, alerts
│   │   ├── api/           app factory, routers, schemas
│   │   ├── eval/          evaluation and results report
│   │   └── cli.py         urjanetra seed | serve | eval
│   ├── tests/             mirrors src/
│   └── data/              generated databases (git-ignored)
├── frontend/
│   ├── package.json  package-lock.json  vite.config.ts  tsconfig.json  index.html
│   └── src/  app/  pages/  components/  charts/  api/  lib/  styles/
├── deploy/                Dockerfile, compose.yaml, mosquitto.conf, hf-space/README.md
├── docs/                  diagrams/, results/, submission/
└── .github/workflows/ci.yml
```

## 11. Run modes and deployment

| Mode | How to run it | What runs |
|---|---|---|
| Local development | `uv run urjanetra seed`, then `uv run urjanetra serve` (API on port 8000) and `npm run dev` in `frontend/` (Vite on port 5173, proxying `/api` to port 8000) | Backend and frontend with hot reload |
| Local full stack with the edge path (P1) | `docker compose -f deploy/compose.yaml up` | App, Mosquitto, the emulated meters with a live simulator, and the edge gateway |
| Hosted demo | Docker image pushed to a Hugging Face Space (Docker SDK, port 7860) | One container: FastAPI serves the API and the built frontend. The story is seeded during the image build, so start-up is fast. |

The hosted demo keeps one shared state for all visitors. Approvals made by one visitor are visible to the next, and "Reset demo" restores the seeded story.

## 12. Configuration and secrets

- **YAML configuration:** `plant.yaml` (plant, channels, motors, shifts, breaks, furnaces, demand limit, mould store, crew limits), `tariff.yaml` (slots and prices), `scenario_demo.yaml` (events, scripted decisions, chapters, default landing day), `actions.yaml` (catalogue) and `alerts/{en,hi}.yaml` (templates).
- **Environment variables** (listed in `.env.example`, never committed with values): `URJANETRA_DATA_DIR`, `URJANETRA_SCENARIO`, `URJANETRA_SEED`, `URJANETRA_ALERT_CHANNEL` (`mock` or `twilio`), `URJANETRA_INGEST_TOKEN`, `MQTT_URL`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_WHATSAPP_FROM`, `ALERT_TEST_RECIPIENTS`.
- Hugging Face Space secrets hold the Twilio values for the hosted demo.

## 13. Testing and quality gates

| Level | Tool | Examples |
|---|---|---|
| Unit | pytest, Vitest | Tariff slots, shift boundaries, SEC with zero tonnes, Indian number formatting |
| Scenario | pytest with seeded runs | Baseline calibration, action effects, determinism, answer-key isolation |
| Evaluation | pytest marked `slow`, running `urjanetra eval` | Targets R1–R7 |
| API | FastAPI `TestClient` | Response shapes, 404, 409 and 422 cases |
| Component | Vitest with Testing Library | Decision dialog, empty and error states |
| End to end (P1) | Playwright | Smoke test and screenshot capture |

CI runs on every push: `ruff check`, `ruff format --check`, `mypy src`, `pytest -m "not slow"` for the backend; `npm run lint`, `npm run typecheck`, `npm test` and `npm run build` for the frontend. Slow evaluation tests run before each release of the hosted demo.

## 14. Security and privacy (prototype scope)

- No secrets in Git. `.env` is ignored, and `.env.example` lists only names.
- `POST /api/ingest` needs a bearer token. Twilio webhooks are rejected unless the signature is valid.
- CORS allows only the app's own origin.
- The role switcher is not authentication. The README and the About panel say so.
- The prototype stores no personal data except team phone numbers for the Twilio sandbox, which live only in Space secrets.

## 15. From prototype to production

| Area | Prototype | Production |
|---|---|---|
| Data source | Plant simulator | Clip-on meters (for example PowerLogic-class), wireless vibration tags, shift tablet |
| Edge | Emulated Modbus meters and a Python gateway (P1) | Industrial Linux gateway with 4G, Modbus RTU and TCP, OPC UA, local alarms, MQTT over TLS |
| Storage | SQLite | PostgreSQL with TimescaleDB, compression and retention policies |
| Compute | One process | API service plus background workers for each plant |
| Users | Role switcher | Phone OTP login with roles for each plant |
| Alerts | In-app preview and Twilio sandbox | WhatsApp Business Platform with approved utility templates, through Meta or an Indian provider |
| Control | Simulated relay for pre-approved loads | Relay or contactor output on the gateway with operator override (not yet in the kit list) |
| Reports | Printable HTML | Signed PDF reports for lenders and the ADEETIE scheme |
| Models | Trained on the simulated baseline | Trained per plant after its own 4-week baseline, with drift monitoring |
| Tenancy | One plant | Many plants, with anonymous cluster benchmarking |
