# UrjaNetra Phase 2 Prototype Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a working, demo-ready software prototype of UrjaNetra on a simulated 240 t/month induction foundry, and produce every Phase 2 submission item by Saturday 21 November 2026.

**Architecture:** A seeded plant simulator feeds the same ingestion service a real gateway would use. A single FastAPI process stores data in SQLite, runs the KPI engine, baseline models, waste rules, anomaly detection, machine health, the melting scheduler, the approval workflow and M&V, and serves a React dashboard. Story mode replays a precomputed 112-day run; Live mode simulates forward from the current time using people's decisions.

**Tech Stack:** Python 3.12, uv, FastAPI, Pydantic v2, SQLAlchemy 2.0 Core, SQLite, pandas, NumPy, scikit-learn, PuLP with CBC, pytest, ruff, mypy; React 19, TypeScript, Vite, React Router 7, TanStack Query 5, Tailwind CSS 4, Apache ECharts, Radix UI, Vitest; Docker and Hugging Face Spaces. P1 adds pymodbus, paho-mqtt, Mosquitto, Twilio and Playwright.

**Spec:** `PRD.md` (requirements and targets), with `ARCHITECTURE.md` (components and data model), `DECISIONS.md` (reasons) and `DESIGN.md` (interface). Executors read the spec before each task (`CLAUDE.md` rule 1).

## Global Constraints

- Python 3.12 through uv; Node.js 24 LTS with npm. Commit `backend/uv.lock` and `frontend/package-lock.json`.
- Use only the dependencies in `ARCHITECTURE.md` section 5. Ask the team before adding any other (`CLAUDE.md` rule 4).
- Seed 42 and scenario `demo`. Simulated day 1 is Monday 5 January 2026; the story has 112 days and ends on Sunday 26 April 2026.
- Store timestamps as UTC Unix seconds aligned to the minute. Plant time zone is `Asia/Kolkata`. Shift A is 06:00–14:00, B is 14:00–22:00, C is 22:00–06:00 and belongs to the date on which it starts. Breaks are 10:00–10:30, 18:00–18:30 and 02:00–02:30.
- One simulated month is 4 weeks with 24 working days (Monday to Saturday) and 240 t of liquid metal.
- Tariff: normal ₹7.50/kWh; peak ₹9.00/kWh from 06:00 to 09:00 and 18:00 to 22:00; solar ₹6.00/kWh from 09:00 to 17:00.
- Emission factor: 0.727 kg CO₂ per kWh.
- Calibration targets: furnace 720 ± 15 kWh/t in the baseline and 655 ± 15 kWh/t with actions A3–A5; plant 928 ± 25 kWh/t in the baseline and 830 ± 25 kWh/t with actions A1–A9; monthly auxiliary energy 14,000 (air), 22,000 (sand plant and fettling), 9,000 (pumps) and 5,000 (lighting and misc) kWh, each ± 5%.
- Plant limits: demand limit 1,187 kW; mould store 3.0 t; crew limits 5 heats in shift A, 5 in B and 3 in C. Scheduler time limit 20 seconds and optimality gap 0.5%.
- Guardrails: last 5 working days; output at least 98% of plan; rejection rate at most the days 1–28 average plus 1.0 percentage point; Checking for 3 working days after any change.
- Machine health levels: warning 2.8 mm/s and alarm 4.5 mm/s RMS.
- Never automated: actions that touch `furnace_power`, `pouring` or `process_settings` can never have the `auto` level.
- Only `sim/` writes `truth_*` tables and only `eval/` reads them.
- Every displayed number has a provenance label, and the "Simulated data" notice is on every screen.
- Interface text follows `DESIGN.md` section 11: plain, complete, polite sentences; sentence case; Indian number format; 24-hour plant time.
- Hindi is used only in alert message templates (`config/alerts/hi.yaml`). The dashboard, reports, API messages and logs are English only.
- Results come only from `urjanetra eval`. Never type a result by hand, and never loosen a target to make a test pass (`CLAUDE.md`).

## Review Focus

1. **Days and shifts with no production** (Sundays, holidays). SEC must show "No production"; it must never divide by zero or show infinity. Tests: Task 10 `test_sec_zero_tonnes`, Task 20 `formatSec(null)`.
2. **Shift C crossing midnight.** Readings at 22:00–23:59 and 00:00–05:59 belong to the shift that started on the earlier date, for KPIs, baselines and guardrails. Tests: Task 2 `test_shift_boundaries`, Task 7 `test_shift_c_attribution`.
3. **Repeated or late inputs:** a batch sent twice after an edge reconnect, a double-clicked Approve, and a WhatsApp reply to an item that was already decided. None may create duplicates or an illegal status change. Tests: Task 7 `test_ingest_idempotent`, Task 15 `test_double_approve`, Task 16 `test_reply_after_decided`, Task 23 pending-button test, Task 29 `test_duplicate_batches_ignored`.
4. **Impossible or slow schedules.** A demand limit or mould store that is too small must return "infeasible" with the limit named, and the solver must stop at its time limit with the best plan found. Tests: Task 17 `test_infeasible_named`, `test_time_limit`.
5. **Too little data.** Models must say "Learning" during days 1–28, and the guardrail must stay Checking until 3 working days of data exist after a change, never Holds early. Tests: Task 14 `test_learning_state`, Task 18 `test_checking_window`.

---

## Timeline and milestones

Today is Wednesday 21 October 2026. Diwali is on Sunday 8 November, so milestone M3 plans for lower capacity.

| Milestone | Dates | Tasks | Exit check |
|---|---|---|---|
| M0 Foundations | Wed 21 – Fri 23 Oct | 1–2 | CI passes on `main`; configuration loads; tariff and shift tests pass |
| M1 Simulated plant and data | Sat 24 – Wed 28 Oct | 3–9 | `urjanetra seed` builds 112 days; calibration tests pass; API serves plant, sim, energy and heats |
| M2 Models and workflow | Thu 29 Oct – Wed 4 Nov | 10–16 | KPIs, baselines, rules, anomalies, machine health, recommendations and alerts work on the seeded story |
| M3 Optimise and verify | Thu 5 – Thu 12 Nov | 17–19 | Scheduler and M&V work; `urjanetra eval` reports R1–R7 |
| M4 Dashboard | Mon 26 Oct – Sat 14 Nov, in parallel | 20–27 | All P0 screens work against the real API |
| M5 Edge path (P1) | Wed 28 Oct – Thu 12 Nov, in parallel | 28–29 | Offline and reconnect demo works in Docker Compose |
| M6 Ship | Sun 15 – Sat 21 Nov | 30–33 | Hosted demo live by 16 Nov; code freeze Tue 17 Nov 18:00; submission on 21 Nov |

## Suggested owners

The team should confirm or rebalance these (`PRD.md` question Q7).

| Person | Tasks |
|---|---|
| Shivansh Gautam | 2, 3, 4, 6, 10, 15, 17, 19, 32 (lead) |
| Aman Soni | 1, 7, 8, 9, 14, 16, 28, 29, 30, 31 |
| Divy Sharma | 5, 11, 12, 13, 18, 33 |
| Rishabh Dev | 20–27, screenshots and video in 32 |

## Definition of done for every task

Backend commands run from `backend/`; frontend commands run from `frontend/`.

1. The task's tests were written first, seen to fail, and now pass.
2. Backend: `uv run ruff check .`, `uv run ruff format --check .` and `uv run mypy src` report no problems. Frontend: `npm run lint`, `npm run typecheck` and `npm test` pass.
3. Any changed API schema has regenerated frontend types (`npm run api:types`).
4. The diff contains only this task's changes and no secrets.
5. One commit per task, using Conventional Commits (`feat(sim): ...`, `test(api): ...`).
6. The completion report in `CLAUDE.md` is written in the pull request or commit description.

---

## M0 Foundations

### Task 1: Repository, tooling and CI

**Owner:** Aman (with the whole team). **Due:** Thu 22 Oct.

**Files:**
- Create: `.gitignore`, `README.md`, `.env.example`, `.github/workflows/ci.yml`
- Create: `backend/pyproject.toml`, `backend/src/urjanetra/__init__.py`, `backend/src/urjanetra/cli.py`
- Create: `frontend/` (Vite React TypeScript template), `frontend/src/App.tsx`, `frontend/src/test/setup.ts`, `frontend/.prettierrc`
- Test: `backend/tests/test_cli.py`, `frontend/src/App.test.tsx`

**Interfaces:**
- Produces: `urjanetra.cli.main(argv: list[str] | None = None) -> int` with `--version`; the console script `urjanetra`.
- Produces: npm scripts `dev`, `build`, `lint`, `typecheck`, `test`, `format:check` and `api:types` (`openapi-typescript openapi.json -o src/api/schema.d.ts`).

- [ ] **Step 1: Create the repository.** Run `git init`, add `.gitignore` (Python, Node, `.env`, `backend/data/`, `frontend/dist/`, `HANDOFF.md`, `*.pptx`), and create the private GitHub repository `lucifer-135/urjanetra` (`PRD.md` question Q8: private until submission; `HANDOFF.md` and the deck stay out).
- [ ] **Step 2: Create the backend project.** Run `uv init --package --name urjanetra --python 3.12 backend`. Add runtime dependencies with `uv add fastapi "uvicorn[standard]" pydantic pydantic-settings sqlalchemy pandas numpy scikit-learn pulp pyyaml` and development dependencies with `uv add --dev pytest ruff mypy types-PyYAML pandas-stubs httpx`. In `pyproject.toml` set ruff `line-length = 100`, mypy `strict = true` with an override `ignore_missing_imports = true` for the modules `sklearn.*` and `pulp.*` only, and pytest markers `slow` and `integration`.
- [ ] **Step 3: Write the failing test** `test_cli_version`: calling `main(["--version"])` prints `urjanetra 0.1.0` and returns 0.
- [ ] **Step 4: Run** `uv run pytest tests/test_cli.py -q`. Expected: FAIL because `urjanetra.cli` has no `main`.
- [ ] **Step 5: Implement** `main` in `cli.py` with `argparse`, and register `urjanetra = "urjanetra.cli:main"` under `[project.scripts]`.
- [ ] **Step 6: Run** the test and the quality gate. Expected: PASS.
- [ ] **Step 7: Create the frontend.** Run `npm create vite@latest frontend -- --template react-ts`. Install `react-router @tanstack/react-query echarts @radix-ui/react-dialog @radix-ui/react-tabs @radix-ui/react-tooltip lucide-react @fontsource-variable/sora @fontsource-variable/dm-sans @fontsource/noto-sans-devanagari`, and as development dependencies `tailwindcss @tailwindcss/vite prettier vitest jsdom @testing-library/react @testing-library/jest-dom @testing-library/user-event openapi-typescript`. Configure the Tailwind Vite plugin and Vitest (`environment: "jsdom"`, `setupFiles: ["./src/test/setup.ts"]`). Proxy `/api` to `http://localhost:8000` in `vite.config.ts`.
- [ ] **Step 8: Write the failing test** `App.test.tsx`: rendering `<App />` shows the text "UrjaNetra". Run `npm test` and confirm it fails, then make `App.tsx` render the name and confirm it passes.
- [ ] **Step 9: Add CI.** `ci.yml` has a backend job (`uv sync`, ruff, ruff format check, mypy, `pytest -m "not slow"`) and a frontend job (`npm ci`, lint, typecheck, test, build). Push and confirm both jobs pass on GitHub.
- [ ] **Step 10: Commit** `chore: scaffold backend, frontend and CI`.

### Task 2: Configuration, time and tariff helpers

**Owner:** Shivansh. **Due:** Fri 23 Oct.

**Files:**
- Create: `backend/src/urjanetra/config/plant.yaml`, `backend/src/urjanetra/config/tariff.yaml`
- Create: `backend/src/urjanetra/domain/config.py`, `domain/time.py`, `domain/tariff.py`
- Test: `backend/tests/domain/test_time.py`, `test_tariff.py`, `test_config.py`

**Interfaces:**
- Produces: Pydantic models `PlantConfig` and `TariffConfig`; `load_plant_config(path: Path | None = None) -> PlantConfig`; `load_tariff_config(path: Path | None = None) -> TariffConfig`.
- Produces: `PLANT_TZ: ZoneInfo`, `SIM_DAY_1: date = date(2026, 1, 5)`, `day_index(ts: int) -> int` (1-based), `day_start_ts(day: int) -> int`, `is_working_day(day: int) -> bool`, `ShiftKey(date: date, shift: Literal["A", "B", "C"])`, `shift_of(ts: int) -> ShiftKey`, `is_break(ts: int, plant: PlantConfig) -> bool`.
- Produces: `TariffSlot(StrEnum)` with `PEAK`, `SOLAR`, `NORMAL`; `slot_of(ts: int, tariff: TariffConfig) -> TariffSlot`; `price_inr_per_kwh(slot: TariffSlot, tariff: TariffConfig) -> float`.

`plant.yaml` holds these values (from `PRD.md` section 7.2): furnaces `F1` and `F2` with `capacity_t: 1.0`, `rated_kw: 650`, `holding_kw: 150`, `lid_extra_kw: 60`, `fixed_loss_kwh: 25`; melting energy `grey: 580` and `sg: 620` kWh/t; `demand_limit_kw: 1187` (1,250 kVA × 0.95, rounded down); `mould_store_t: 3.0`; crew limits `{A: 5, B: 5, C: 3}`; production `mean_t_per_day: 10.0`, `sd_t_per_day: 0.8`, `min_t: 8.0`, `max_t: 12.0`, `sg_share_mean: 0.40`, `sg_share_sd: 0.08`; `casting_yield: 0.65`; `reject_rate_mean: 0.040`, `reject_rate_sd: 0.005`; channels `INC, F1, F2, AIR, SAND, FETT, PUMP, MISC` with their groups; motors `M-AIR, M-SAND, M-PUMP` with `warn_mm_s: 2.8` and `alarm_mm_s: 4.5`; `emission_kg_per_kwh: 0.727`.

- [ ] **Step 1: Write the failing tests.**
  - `test_shift_boundaries`: plant times on 5 Jan 2026 at 05:59 → `ShiftKey(date(2026, 1, 4), "C")`; 06:00 → `(2026-01-05, "A")`; 13:59 → A; 14:00 → B; 22:00 → `(2026-01-05, "C")`; 23:59 → `(2026-01-05, "C")`.
  - `test_day_index`: 5 Jan 2026 00:00 → 1; 26 Apr 2026 23:59 → 112.
  - `test_is_working_day`: day 6 → True; day 7 → False.
  - `test_breaks`: 10:00 and 10:29 → True; 10:30 → False; 02:15 → True.
  - `test_slot_of`: 05:59 NORMAL, 06:00 PEAK, 08:59 PEAK, 09:00 SOLAR, 16:59 SOLAR, 17:00 NORMAL, 18:00 PEAK, 21:59 PEAK, 22:00 NORMAL.
  - `test_prices`: PEAK 9.00, SOLAR 6.00, NORMAL 7.50.
  - `test_overlapping_slots_rejected`: a tariff file where solar overlaps peak raises `ValidationError`.
  - `test_plant_config_values`: `demand_limit_kw == 1187` and `crew_max == {"A": 5, "B": 5, "C": 3}`.
- [ ] **Step 2: Run** `uv run pytest tests/domain -q`. Expected: FAIL (modules missing).
- [ ] **Step 3: Implement** the models and helpers. Convert between UTC and plant time only in `domain/time.py`.
- [ ] **Step 4: Run** the tests and the quality gate. Expected: PASS.
- [ ] **Step 5: Commit** `feat(domain): plant config, shifts and tariff slots`.

---

## M1 Simulated plant and data

### Task 3: Production plan and heats

**Owner:** Shivansh. **Due:** Sat 24 Oct.

**Files:**
- Create: `backend/src/urjanetra/sim/rng.py`, `sim/production.py`, `sim/heats.py`
- Test: `backend/tests/sim/test_production.py`, `test_heats.py`

**Interfaces:**
- Consumes: `PlantConfig`, `day_start_ts`, `is_working_day` (Task 2).
- Produces: `Stream(IntEnum)` with `PRODUCTION = 1`, `WEATHER = 2`, `HEAT_PRACTICE = 3`, `EVENTS = 4`, `QUALITY = 5`, `METER_NOISE_BASE = 100`; `rng_for(seed: int, day: int, stream: int) -> numpy.random.Generator` built from `default_rng([seed, day, stream])`.
- Produces: `DayProductionPlan(day: int, working: bool, planned_t: float, sg_share: float)`; `plan_day(day: int, plant: PlantConfig, seed: int) -> DayProductionPlan`.
- Produces: `FurnacePractice(hold_mean_min: float, lid_open_fraction: float, charge_mean_t: float, melt_energy_factor: float)` with `BASELINE_PRACTICE = FurnacePractice(30.0, 0.50, 0.92, 1.00)`.
- Produces: `HeatSpec(heat_no: int, alloy: Literal["grey", "sg"], charge_t: float)`; `split_into_heats(plan: DayProductionPlan, practice: FurnacePractice, plant: PlantConfig, rng: Generator) -> list[HeatSpec]`.
- Produces: `ScheduledHeat(spec: HeatSpec, furnace: str, start_ts: int)`; `habit_schedule(heats: list[HeatSpec], day: int) -> list[ScheduledHeat]`.

Daily tonnes are drawn from a normal distribution, clipped to 8–12 t, and then rescaled so that each 4-week period totals exactly 240 t (the monthly order book). The heat count is `round(planned_t / charge_mean_t)`, increased by one if the average charge would exceed the 1.0 t crucible. The habit schedule starts at 00:30, spaces heats evenly so the last heat ends by 24:00, and alternates F1 and F2.

- [ ] **Step 1: Write the failing tests.**
  - `test_working_days`: days 1–28 have 24 working days; every Sunday has `planned_t == 0`.
  - `test_monthly_total`: each 4-week period sums to 240.0 t (± 0.01).
  - `test_sg_share_range`: every working day has `0.2 <= sg_share <= 0.6`.
  - `test_common_random_numbers`: calling `plan_day` for day 50 then day 3 gives the same results as calling day 3 then day 50.
  - `test_split_heats`: charges sum to `planned_t` (± 1e-9); no charge exceeds 1.0 t; mean charge over days 1–28 is 0.92 ± 0.02 with `BASELINE_PRACTICE` and 0.98 ± 0.02 with `charge_mean_t = 0.98`.
  - `test_habit_schedule`: start times are evenly spaced, furnaces alternate, and the last start leaves 100 minutes before midnight.
- [ ] **Step 2: Run** `uv run pytest tests/sim/test_production.py tests/sim/test_heats.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the functions above. Each random draw uses its own stream so that decisions never shift the production plan.
- [ ] **Step 4: Run** the tests and the quality gate. Expected: PASS.
- [ ] **Step 5: Commit** `feat(sim): production plan, heats and habit schedule`.

### Task 4: Furnace energy model

**Owner:** Shivansh. **Due:** Sun 25 Oct.

**Files:**
- Create: `backend/src/urjanetra/sim/furnace.py`
- Test: `backend/tests/sim/test_furnace.py`

**Interfaces:**
- Consumes: `ScheduledHeat`, `FurnacePractice`, `rng_for` (Task 3).
- Produces: `HeatResult(heat_id: str, furnace: str, alloy: str, charge_t: float, start_ts: int, melt_min: int, hold_min: int, lid_open_min: int, tap_ts: int, kwh: float, tap_temp_c: float)`; `run_heat(heat: ScheduledHeat, practice: FurnacePractice, plant: PlantConfig, rng: Generator) -> HeatResult`; `furnace_minutes(results: list[HeatResult], day: int) -> dict[str, numpy.ndarray]` returning 1,440 kW values for `F1` and `F2`.

Model: `melt_min = round((charge_t × melt_energy[alloy] × melt_energy_factor + fixed_loss_kwh) ÷ rated_kw × 60)`. Holding time is lognormal with mean `hold_mean_min` and coefficient of variation 0.35. `lid_open_min = round(hold_min × lid_open_fraction × uniform(0.8, 1.2))`. The 1-minute profile runs at `rated_kw` while melting and at `holding_kw` (plus `lid_extra_kw` while the lid is open) while holding. `kwh` is the sum of the profile ÷ 60, so profile and heat energy always agree. Tapping temperature is 1,480 °C for grey iron and 1,520 °C for SG iron, ± 10 °C.

- [ ] **Step 1: Write the failing tests.**
  - `test_baseline_calibration`: days 1–28 with `BASELINE_PRACTICE` give furnace kWh ÷ liquid tonnes of 720 ± 15.
  - `test_improved_calibration`: `FurnacePractice(15.0, 0.15, 0.98, 0.98)` gives 655 ± 15 kWh/t.
  - `test_profile_matches_heat`: for every heat, the profile energy equals `kwh` within 0.5%.
  - `test_no_overlap_on_furnace`: in the habit schedule, heats on the same furnace never overlap.
- [ ] **Step 2: Run** `uv run pytest tests/sim/test_furnace.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** `run_heat` and `furnace_minutes`. If the calibration test misses its target, tune only the values in `plant.yaml` and record the final values in the commit message.
- [ ] **Step 4: Run** the tests and the quality gate. Expected: PASS.
- [ ] **Step 5: Commit** `feat(sim): furnace heat energy and 1-minute profiles`.

### Task 5: Auxiliary loads, motor tags and weather

**Owner:** Divy. **Due:** Mon 26 Oct.

**Files:**
- Create: `backend/src/urjanetra/sim/weather.py`, `sim/aux_loads.py`, `sim/motors.py`
- Test: `backend/tests/sim/test_weather.py`, `test_aux_loads.py`, `test_motors.py`

**Interfaces:**
- Consumes: `rng_for`, `PlantConfig`, `is_break`, `furnace_minutes` output (Tasks 2–4).
- Produces: `ambient_c(day: int, seed: int) -> numpy.ndarray` (1,440 values). Daily mean rises linearly from 22 °C on day 1 to 31 °C on day 112, with a ± 5 °C daily cycle peaking at 15:00 and small noise.
- Produces: `AuxBehaviour` dataclass with defaults `leak_fraction = 0.30`, `compressor_on_in_breaks = True`, `compressor_on_sunday_prob = 0.5`, `motor_idle_running = True`, `pumps_follow_furnace = False`, `daylight_lights_on = True`, `extra_air_leak_kw = 0.0`, `pump_wear_factor = 1.0`, `sand_left_running = False`, `extra_fettling_shift = False`.
- Produces: `aux_minutes(day: int, furnace_on: numpy.ndarray, behaviour: AuxBehaviour, plant: PlantConfig, seed: int) -> dict[str, numpy.ndarray]` for `AIR`, `SAND`, `FETT`, `PUMP` and `MISC`.
- Produces: `MotorReading(motor_id: str, ts: int, vib_mm_s: float, temp_c: float)`; `motor_tags(day: int, aux: dict[str, numpy.ndarray], wear: dict[str, float], ambient: numpy.ndarray, seed: int) -> list[MotorReading]` at 10-minute intervals.

Starting values to calibrate: compressor demand 18 kW in production plus `leak_fraction × 18` kW of leaks, and 8 kW unloaded running plus leaks when it is on without demand; sand plant 45 kW loaded in batch cycles with 16 kW idle running in gaps of 4–20 minutes and in breaks; fettling 25 kW in shifts A and B with 8 kW idle running; pumps 13.4 kW all day, or half when `pumps_follow_furnace` is on and both furnaces have been off for over 60 minutes; lighting 5 kW (off from 09:00 to 16:00 when `daylight_lights_on` is False) plus 2 kW of other loads in working shifts. Pump power rises by 0.5% and compressor power by 0.3% for each °C above 25 °C. Healthy vibration is about 1.5 mm/s while running.

- [ ] **Step 1: Write the failing tests.**
  - `test_weather_seasonal`: the mean of days 1–7 is 22 ± 1.5 °C and of days 106–112 is 31 ± 1.5 °C.
  - `test_aux_baseline_calibration`: days 1–28 with default behaviour give 14,000 (AIR), 22,000 (SAND + FETT), 9,000 (PUMP) and 5,000 (MISC) kWh, each ± 5%.
  - `test_aux_improved`: with `leak_fraction = 0.10`, `compressor_on_in_breaks = False`, `compressor_on_sunday_prob = 0`, `motor_idle_running = False`, `pumps_follow_furnace = True` and `daylight_lights_on = False`, the same seed gives −25%, −12%, −15% and −10% (each ± 3 percentage points).
  - `test_motor_tags_healthy`: M-SAND running vibration over days 1–28 has a median in [1.3, 1.7] mm/s and a scaled MAD below 0.25.
  - `test_wear_curve`: with the E2 wear curve (onset day 55) and no repair, M-SAND daily median vibration first reaches 4.5 mm/s on day 80 ± 2.
- [ ] **Step 2: Run** `uv run pytest tests/sim -q`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement** the functions. Tune only parameter values to meet the calibration tests.
- [ ] **Step 4: Run** the tests and the quality gate. Expected: PASS.
- [ ] **Step 5: Commit** `feat(sim): auxiliary loads, motor tags and weather`.

### Task 6: Scenario, effects and the simulation engine

**Owner:** Shivansh (with Divy). **Due:** Tue 27 Oct.

**Files:**
- Create: `backend/src/urjanetra/config/scenario_demo.yaml`
- Create: `backend/src/urjanetra/domain/batch.py`, `sim/scenario.py`, `sim/effects.py`, `sim/quality.py`, `sim/engine.py`
- Test: `backend/tests/sim/test_engine.py`, `backend/tests/test_answer_key_isolation.py`

**Interfaces:**
- Consumes: everything from Tasks 2–5.
- Produces (`domain/batch.py`): frozen dataclasses `PowerReading(channel: str, ts: int, kw: float)`, `HeatRecord` (fields of `HeatResult` plus `liquid_t`), `ShiftProductionRecord(date: date, shift: str, planned_t: float, liquid_t: float, good_castings_t: float, rejected_t: float, sg_share: float, ambient_c: float)` (ambient is the shift average from the gateway's temperature sensor), `IngestBatch(readings, motor_readings, heats, shift_production)` (tuples), and `TruthLabel(kind: Literal["loss", "event", "action_effect"], code: str, channel: str | None, start_ts: int, end_ts: int, true_kwh: float, detail: dict[str, float])`.
- Produces: `Scenario` model loaded by `load_scenario(name: str) -> Scenario`, with `events`, `scripted_decisions`, `chapters` and `landing_day`; `ActiveEvent(code: str, start_ts: int, params: dict[str, float])` for an event that is active at a given time.
- Produces: `ActionParams = dict[str, float]`; `PlantBehaviour(practice: FurnacePractice, aux: AuxBehaviour, use_plan: bool)`; `behaviour_for(actions: Mapping[str, ActionParams], events: Sequence[ActiveEvent], plant: PlantConfig) -> PlantBehaviour`. This is the only place where an action code changes the plant.
- Produces: `PlantSimulator(plant, tariff, scenario, seed)` with `simulate_window(start_ts: int, end_ts: int, behaviour: PlantBehaviour, plan: Sequence[ScheduledHeat] | None = None) -> SimWindow`, where `SimWindow(batch: IngestBatch, labels: tuple[TruthLabel, ...])`.

Encode the events and chapters in `PRD.md` sections 5 and 7.5 in `scenario_demo.yaml`: E1 day 38 14:20 (+8 kW on AIR, until A1 takes effect); E2 day 55 onwards (M-SAND wear); E3 day 60 onwards (PUMP power +10% over 20 days, with matching vibration); E4 day 49 06:00 (sand plant left running); the extra fettling shift on day 56; `landing_day: 66`. The quality model in `sim/quality.py` sets SG iron rejects to 8% when the holding mean is below 14 minutes, otherwise 4.0% ± 0.5 percentage points.

- [ ] **Step 1: Write the failing tests.**
  - `test_determinism`: two simulators with seed 42 produce the same SHA-256 hash of day 10's sorted readings.
  - `test_actions_change_only_their_channels`: simulating day 40 with and without A1 changes only `AIR` and `INC`; every other channel is identical.
  - `test_e1_step`: on day 38 after 14:20, AIR is 8 ± 0.5 kW higher than in a run without E1.
  - `test_e4_sunday`: on day 49 from 06:00, SAND draws its idle power with no production.
  - `test_quality_drift`: with a 12-minute holding mean, SG rejects over a week are 8 ± 1% and overall rejects are 5.6 ± 0.6%.
  - `test_labels_written`: a baseline day returns loss labels L1–L5 with `true_kwh > 0`.
  - `test_full_month_targets` (marked `slow`): days 1–28 give plant SEC 928 ± 25 kWh/t; with A1–A9 in effect for days 29–56 the plant gives 830 ± 25 kWh/t.
  - `test_answer_key_isolation`: no file under `analytics/`, `workflow/`, `runtime/` or `api/` contains the text `truth_`.
- [ ] **Step 2: Run** `uv run pytest tests/sim/test_engine.py tests/test_answer_key_isolation.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the batch types, scenario loader, effects, quality model and engine. The engine fixes each day's plan at the first window of that day and slices it for later windows.
- [ ] **Step 4: Run** the tests, including `-m slow`, and the quality gate. Expected: PASS.
- [ ] **Step 5: Commit** `feat(sim): scenario, effects and simulation engine`.

### Task 7: Store, ingestion and rollups

**Owner:** Aman. **Due:** Tue 27 Oct.

**Files:**
- Create: `backend/src/urjanetra/store/db.py`, `store/tables.py`, `ingest/service.py`, `ingest/rollup.py`
- Test: `backend/tests/ingest/test_service.py`, `test_rollup.py`

**Interfaces:**
- Consumes: `IngestBatch` (Task 6), `shift_of`, `slot_of` (Task 2).
- Produces: `make_engine(path: Path) -> Engine` (WAL mode, foreign keys on); `create_schema(engine: Engine) -> None` with every table in `ARCHITECTURE.md` section 7.
- Produces: `IngestResult(inserted: int, duplicates: int)`; `ingest(conn: Connection, batch: IngestBatch) -> IngestResult`. Raises `ValueError` naming the channel for an unknown channel, a negative power value or a timestamp not aligned to the minute. Computes `MISC = INC − (F1 + F2 + AIR + SAND + FETT + PUMP)` for each complete minute.
- Produces: `rollup_15min(conn: Connection, start_ts: int, end_ts: int) -> int`; `rollup_shift(conn: Connection, shift: ShiftKey) -> None` (fills `shift_energy` by group and tariff slot).

- [ ] **Step 1: Write the failing tests.**
  - `test_ingest_idempotent`: ingesting the same batch twice returns `inserted == 0` and `duplicates == len(readings)` the second time, and the row count is unchanged.
  - `test_rejects_bad_reading`: a negative reading on `AIR` raises `ValueError` whose message contains `AIR`.
  - `test_misc_derived`: `MISC` equals `INC` minus the metered loads within 1e-6.
  - `test_rollup_matches_minutes`: the sum of 15-minute kWh equals the sum of minute kW ÷ 60 within 0.1%.
  - `test_shift_c_attribution`: readings at 23:00 on day 10 and 03:00 on day 11 both roll into the shift (day 10's date, "C").
  - `test_tariff_slot_tag`: the interval starting 08:45 is `peak` and the one starting 09:00 is `solar`.
- [ ] **Step 2: Run** `uv run pytest tests/ingest -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the schema with SQLAlchemy Core and the ingestion and rollup functions. Use `INSERT ... ON CONFLICT DO NOTHING` for readings.
- [ ] **Step 4: Run** the tests and the quality gate. Expected: PASS.
- [ ] **Step 5: Commit** `feat(store): schema, idempotent ingestion and rollups`.

### Task 8: Runtime clock, pipeline, seeding and modes

**Owner:** Aman. **Due:** Wed 28 Oct.

**Files:**
- Create: `backend/src/urjanetra/runtime/clock.py`, `runtime/pipeline.py`, `runtime/story.py`
- Modify: `backend/src/urjanetra/cli.py` (add `seed`)
- Test: `backend/tests/runtime/test_clock.py`, `test_story.py`

**Interfaces:**
- Consumes: `PlantSimulator` (Task 6), `ingest`, `rollup_15min`, `rollup_shift` (Task 7).
- Produces: `SimClock(conn: Connection)` with `now() -> int`, `set_now(ts: int) -> None`, `mode() -> Literal["story", "live"]`, `set_mode(mode) -> None`.
- Produces: `RuntimeContext(conn, plant, tariff, scenario, seed, simulator)`; `behaviour_at(ctx: RuntimeContext, ts: int) -> PlantBehaviour` (scenario events only for now; Task 15 adds approved actions).
- Produces: step types `WindowStep = Callable[[RuntimeContext, int, int], None]` (context, window start, window end), `DailyStep = Callable[[RuntimeContext, int], None]` and `PlanningStep = Callable[[RuntimeContext, int], None]` (context, day); `Pipeline(window_steps: list[WindowStep], daily_steps: list[DailyStep], planning_steps: list[PlanningStep])`; `default_pipeline() -> Pipeline`. Later tasks append their step to `default_pipeline()`.
- Produces: `run_window(ctx: RuntimeContext, pipeline: Pipeline, start_ts: int, end_ts: int) -> None`; `SeedReport(days: int, story_path: Path, counterfactual_path: Path, seconds: float)`; `seed_story(out_dir: Path, seed: int = 42, scenario: str = "demo") -> SeedReport` writing `story.sqlite` and `counterfactual.sqlite`; `branch_at(ctx: RuntimeContext, ts: int) -> None`; `step_live(ctx: RuntimeContext, minutes: int) -> None`; `reset_runtime(data_dir: Path) -> Path`.
- Produces: CLI `urjanetra seed [--seed 42] [--scenario demo] [--out data]`.

Seeding uses 60-minute windows. Daily steps run at 23:59. Planning steps run at 18:00 on working days.

- [ ] **Step 1: Write the failing tests.**
  - `test_seed_creates_112_days`: after seeding, `reading_1min` has 112 × 1,440 × 8 rows and `shift_production` has 112 × 3 rows.
  - `test_seed_is_deterministic`: two seeds into different folders give identical SHA-256 hashes of `shift_energy`.
  - `test_counterfactual_has_no_events`: the counterfactual database has no E1 step on day 38.
  - `test_branch_deletes_future`: after `branch_at` at day 40 12:00, no reading has `ts` later than that time.
  - `test_live_step`: `step_live(ctx, 60)` adds 60 minutes for every channel.
  - `test_reset_restores_story`: after a live step and `reset_runtime`, the runtime database equals `story.sqlite`.
- [ ] **Step 2: Run** `uv run pytest tests/runtime -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the clock, pipeline, seeding, branching, live stepping and reset, and the `seed` command.
- [ ] **Step 4: Run** the tests and the quality gate. Also run `uv run urjanetra seed` and record how long it takes in the commit message.
- [ ] **Step 5: Commit** `feat(runtime): sim clock, pipeline, seeding and live mode`.

### Task 9: API foundation

**Owner:** Aman. **Due:** Wed 28 Oct.

**Files:**
- Create: `backend/src/urjanetra/settings.py`, `api/app.py`, `api/schemas.py`, `api/deps.py`, `api/routers/sim.py`, `api/routers/plant.py`, `api/routers/energy.py`, `api/routers/heats.py`
- Modify: `backend/src/urjanetra/cli.py` (add `serve` and `openapi`)
- Test: `backend/tests/api/test_sim.py`, `test_plant.py`, `test_energy.py`, `test_app.py`

**Interfaces:**
- Consumes: `SimClock`, `branch_at`, `step_live`, `reset_runtime` (Task 8).
- Produces: `Settings` (pydantic-settings; the variables in `ARCHITECTURE.md` section 12); `create_app(settings: Settings | None = None) -> FastAPI`.
- Produces: endpoints `GET /api/health`, `GET /api/sim`, `POST /api/sim/seek`, `POST /api/sim/step`, `POST /api/sim/mode`, `POST /api/sim/reset`, `GET /api/plant`, `GET /api/energy/series`, `GET /api/heats`. Errors return `{"message": "<plain sentence>"}` with 404, 409 or 422.
- Produces: CLI `urjanetra serve [--port 8000]` and `urjanetra openapi --out ../frontend/openapi.json`.

- [ ] **Step 1: Write the failing tests.**
  - `test_health`: `GET /api/health` returns 200 and `{"status": "ok"}`.
  - `test_sim_seek`: `POST /api/sim/seek {"day": 38}` and then `GET /api/sim` returns `day == 38` and `mode == "story"`.
  - `test_seek_out_of_range`: seeking to day 113 returns 422 with a message that mentions 112.
  - `test_plant`: `GET /api/plant` lists 8 channels, 3 motors and 6 tariff segments.
  - `test_energy_downsampling`: a 1-day range returns 1-minute points, a 7-day range returns 15-minute points, and a 14-day range returns hourly points.
  - `test_as_of`: with the clock at day 38 12:00, `GET /api/energy/series` returns no point after that time.
  - `test_openapi_paths`: the schema contains `/api/sim/seek` and `/api/energy/series`.
- [ ] **Step 2: Run** `uv run pytest tests/api -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the app factory, routers and commands. Mount the frontend's `dist` folder at `/` when it exists.
- [ ] **Step 4: Run** the tests and the quality gate. Then run `uv run urjanetra openapi --out ../frontend/openapi.json` and `npm run api:types` in `frontend/`. Add a CI step that regenerates both files and fails if `git diff --exit-code` shows a change.
- [ ] **Step 5: Commit** `feat(api): app factory, sim, plant, energy and heats endpoints`.

---

## M2 Models and workflow

### Task 10: KPI engine

**Owner:** Shivansh. **Due:** Fri 30 Oct.

**Files:**
- Create: `backend/src/urjanetra/analytics/kpis.py`, `api/routers/kpis.py`
- Test: `backend/tests/analytics/test_kpis.py`, `backend/tests/api/test_kpis.py`

**Interfaces:**
- Consumes: `shift_energy`, `shift_production` (Task 7).
- Produces: `sec(kwh: float, tonnes: float) -> float | None`; `shift_kpis(conn: Connection, from_day: int, to_day: int) -> pandas.DataFrame` with columns `date, shift, working, liquid_t, moulding_t, sg_share, ambient_c, good_t, kwh_total, kwh_furnace, kwh_air, kwh_sand_fettling, kwh_pumps, kwh_lighting_misc, cost_inr, kg_co2, sec_plant, sec_furnace, energy_per_good_t, reject_rate, peak_share`; `KpiSummary(from_ts: int, to_ts: int, liquid_t: float, kwh_total: float, sec_plant: float | None, sec_furnace: float | None, energy_per_good_t: float | None, cost_inr: float, kg_co2: float, reject_rate: float | None, peak_share: float | None)`; `period_summary(conn: Connection, from_ts: int, to_ts: int) -> KpiSummary`.
- Produces: `GET /api/kpis/shifts` and `GET /api/kpis/summary`.

- [ ] **Step 1: Write the failing tests.**
  - `test_sec_zero_tonnes`: `sec(500.0, 0.0) is None`, and Sunday rows have `sec_plant` set to None.
  - `test_cost_known_day`: a fixture with 1 kWh in each slot type costs 9.00 + 6.00 + 7.50 = ₹22.50.
  - `test_co2`: 1,000 kWh gives 727 kg.
  - `test_baseline_month_kpis`: on the seeded story, days 1–28 give plant SEC 928 ± 25 kWh/t and a peak share of 0.30 ± 0.04.
  - `test_api_summary`: `GET /api/kpis/summary?period=week` returns `sec_plant` and `peak_share` fields.
- [ ] **Step 2: Run** `uv run pytest tests/analytics/test_kpis.py tests/api/test_kpis.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the functions and the router.
- [ ] **Step 4: Run** the tests and the quality gate. Expected: PASS.
- [ ] **Step 5: Commit** `feat(analytics): KPI engine and KPI endpoints`.

### Task 11: Baseline models

**Owner:** Divy. **Due:** Sat 31 Oct.

**Files:**
- Create: `backend/src/urjanetra/analytics/baseline.py`
- Modify: `backend/src/urjanetra/runtime/pipeline.py` (fit and freeze at the end of day 28)
- Test: `backend/tests/analytics/test_baseline.py`

**Interfaces:**
- Consumes: `shift_kpis` (Task 10), including its `working`, `moulding_t`, `sg_share` and `ambient_c` columns.
- Produces: `FitStats(r2: float, cv_rmse: float, nmbe: float, n: int)`; `fit_stats(actual: numpy.ndarray, predicted: numpy.ndarray, n_params: int) -> FitStats`, where CV(RMSE) = √(Σ(y − ŷ)² ÷ (n − p)) ÷ ȳ and NMBE = Σ(y − ŷ) ÷ ((n − p) × ȳ).
- Produces: `GroupBaseline(group: str, features: list[str], intercept: float, coefs: dict[str, float], stats: FitStats)`; `fit_baselines(shift_df: pandas.DataFrame) -> dict[str, GroupBaseline]` using the features in `ARCHITECTURE.md` section 6.6; `predict(models: dict[str, GroupBaseline], shift_df: pandas.DataFrame) -> pandas.DataFrame`; `store_models(conn, models)`; `load_models(conn) -> dict[str, GroupBaseline]`.

- [ ] **Step 1: Write the failing tests.**
  - `test_fit_stats_known`: actual `[10, 12, 14]`, predicted `[11, 12, 13]`, `n_params = 1` gives `cv_rmse == 1/12`, `nmbe == 0.0` and `r2 == 0.75`.
  - `test_r1_holdout`: training on days 1–21 and testing on days 22–28, daily plant energy has CV(RMSE) ≤ 0.10 and |NMBE| ≤ 0.02.
  - `test_furnace_coefficient`: the furnace coefficient for `liquid_t` is 720 ± 60 kWh/t.
  - `test_models_frozen`: after seeding, `baseline_model.trained_to` is day 28 for every group, and no later row exists.
- [ ] **Step 2: Run** `uv run pytest tests/analytics/test_baseline.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** with scikit-learn `LinearRegression`, and add the day-28 step to `default_pipeline()`.
- [ ] **Step 4: Run** the tests and the quality gate. Expected: PASS.
- [ ] **Step 5: Commit** `feat(analytics): shift-level baseline models with fit statistics`.

### Task 12: Waste rules

**Owner:** Divy. **Due:** Mon 2 Nov.

**Files:**
- Create: `backend/src/urjanetra/analytics/rules.py`, `api/routers/events.py`
- Modify: `backend/src/urjanetra/runtime/pipeline.py` (learn references at the end of day 28; evaluate rules after each window)
- Test: `backend/tests/analytics/test_rules.py`

**Interfaces:**
- Consumes: `reading_1min`, `interval_15min`, `heat`, `shift_production`, tariff helpers.
- Produces: `RuleReferences` (best-quartile holding minutes, lid-closed holding kW, no-load thresholds for SAND and FETT, compressor loaded kW, lighting night level, pump full power); `learn_references(conn: Connection, first_day: int = 1, last_day: int = 28) -> RuleReferences`.
- Produces: `WasteEventDraft(rule_code: str, channel: str, start_ts: int, detected_ts: int, end_ts: int | None, kwh_per_day: float, inr_per_day: float, confidence: Literal["high", "medium"], evidence: dict[str, float])`; `evaluate_rules(conn, refs: RuleReferences | None, plant, tariff, start_ts: int, end_ts: int) -> list[WasteEventDraft]`; `store_events(conn, drafts) -> list[int]` (extends an open event with the same rule and channel instead of creating a new one).
- Produces: `GET /api/events`.

Rule conditions and thresholds are in `ARCHITECTURE.md` section 6.7. Before day 29, only W-AIR-BREAK and W-IDLE run, with Inform level and thresholds from `plant.yaml`.

- [ ] **Step 1: Write the failing tests.**
  - `test_learning_phase_basic_only`: on day 7 only W-AIR-BREAK and W-IDLE events exist.
  - `test_air_break_timing`: on day 7 (compressor on all Sunday) a W-AIR-BREAK event is detected by 00:15.
  - `test_e4_timing`: on day 49 a W-IDLE event on SAND is detected by 06:30.
  - `test_chronic_losses_found`: by the end of day 31, W-AIR-LEAK, W-HOLD, W-LID, W-PART, W-PEAK, W-IDLE, W-PUMP and W-LIGHT have each fired, and the estimated kWh per day for each loss L1–L5 is within ±25% of the true value. The test reads the true values with a direct query on `truth_label`; code under `analytics/` must not.
  - `test_events_endpoint`: `GET /api/events` with the clock at day 49 07:00 includes the W-IDLE event on SAND from that morning.
- [ ] **Step 2: Run** `uv run pytest tests/analytics/test_rules.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the references, the nine rules, event storage and the router.
- [ ] **Step 4: Run** the tests and the quality gate. Expected: PASS.
- [ ] **Step 5: Commit** `feat(analytics): engineering waste rules`.

### Task 13: Anomaly detection

**Owner:** Divy. **Due:** Tue 3 Nov.

**Files:**
- Create: `backend/src/urjanetra/analytics/anomaly.py`
- Modify: `backend/src/urjanetra/runtime/pipeline.py`
- Test: `backend/tests/analytics/test_anomaly.py`

**Interfaces:**
- Consumes: `interval_15min`, `WasteEventDraft`, `store_events` (Task 12).
- Produces: `features_15min(conn: Connection, from_ts: int, to_ts: int) -> pandas.DataFrame` (mean, maximum and standard deviation of kW, hour as sine and cosine, working shift, break, furnace-on minutes); `AnomalyModels` (one `IsolationForest(n_estimators=200, random_state=seed)` per channel plus thresholds at the 1st and 0.2nd percentiles of training scores); `train_anomaly(features: pandas.DataFrame, seed: int) -> AnomalyModels`; `anomaly_events(models: AnomalyModels, features: pandas.DataFrame) -> list[WasteEventDraft]` (rule code `ANOMALY`, two or more consecutive slots).

- [ ] **Step 1: Write the failing tests.**
  - `test_e1_detected`: on day 38 an `ANOMALY` event on AIR starts between 14:15 and 15:00 and is detected by 22:20.
  - `test_false_alert_rate`: on the counterfactual database, weeks 5–16 produce at most 12 anomaly events.
  - `test_training_deterministic`: training twice with seed 42 gives identical thresholds.
- [ ] **Step 2: Run** `uv run pytest tests/analytics/test_anomaly.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the features, training at the end of day 28, and scoring after each window.
- [ ] **Step 4: Run** the tests and the quality gate. Expected: PASS.
- [ ] **Step 5: Commit** `feat(analytics): isolation forest anomaly detection`.

### Task 14: Machine health

**Owner:** Aman. **Due:** Mon 2 Nov.

**Files:**
- Create: `backend/src/urjanetra/analytics/health.py`, `api/routers/machines.py`
- Modify: `backend/src/urjanetra/runtime/pipeline.py`
- Test: `backend/tests/analytics/test_health.py`

**Interfaces:**
- Consumes: `motor_reading`, `reading_1min`, ambient temperature.
- Produces: `HealthyRef(motor_id: str, vib_median: float, vib_mad: float, temp_median: float, temp_mad: float, kw_median: float, kw_mad: float)`; `learn_healthy(conn: Connection, motor_id: str, first_day: int = 1, last_day: int = 28) -> HealthyRef`; `score_from_z(z: float) -> float`; `MotorHealth(motor_id: str, day: int, score: float | None, state: Literal["learning", "healthy", "watch", "warning", "alarm"], days_to_alarm: float | None, z: float | None)`; `health_for_day(conn: Connection, ref: HealthyRef | None, motor_id: str, day: int) -> MotorHealth`.
- Produces: `GET /api/machines` and `GET /api/machines/{motor_id}/series`.

- [ ] **Step 1: Write the failing tests.**
  - `test_score_from_z`: z of 1 and 2 give 100; 6 gives 50; 10 and 12 give 0.
  - `test_learning_state`: day 20 gives state `learning` and score None.
  - `test_days_to_alarm`: daily medians 3.0, 3.1, … 3.6 with alarm 4.5 give 9.0 days.
  - `test_not_rising`: a flat series gives `days_to_alarm is None`.
  - `test_e2_lead_time`: in the story, M-SAND's first Warning day is at least 7 days before the counterfactual first reaches 4.5 mm/s.
  - `test_healthy_motor_stays_healthy`: M-AIR never falls below Watch on days 29–112.
- [ ] **Step 2: Run** `uv run pytest tests/analytics/test_health.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the functions in `ARCHITECTURE.md` section 6.8, the daily step and the router.
- [ ] **Step 4: Run** the tests and the quality gate. Expected: PASS.
- [ ] **Step 5: Commit** `feat(analytics): machine health score and days to alarm`.

### Task 15: Recommendations, constraint check, approvals and event log

**Owner:** Shivansh. **Due:** Tue 3 Nov.

**Files:**
- Create: `backend/src/urjanetra/config/actions.yaml`
- Create: `backend/src/urjanetra/workflow/catalogue.py`, `workflow/constraints.py`, `workflow/events.py`, `workflow/decisions.py`, `workflow/recommend.py`, `runtime/autopilot.py`, `api/routers/recommendations.py`, `api/routers/audit.py`
- Modify: `backend/src/urjanetra/runtime/pipeline.py` (`behaviour_at` reads approved actions; recommend after detection steps), `runtime/story.py` (apply scripted decisions while seeding)
- Test: `backend/tests/workflow/test_catalogue.py`, `test_constraints.py`, `test_decisions.py`, `test_recommend.py`, `backend/tests/api/test_recommendations.py`

**Interfaces:**
- Consumes: `WasteEventDraft` (Tasks 12–13), `MotorHealth` (Task 14), `behaviour_for` (Task 6).
- Produces: `Touch(StrEnum)` (`non_critical_load`, `furnace_practice`, `furnace_power`, `pouring`, `process_settings`, `schedule`, `maintenance`, `utility_interlock`); `ActionSpec(code: str, level: Literal["inform", "approve", "auto"], touches: frozenset[Touch], checks: tuple[str, ...], default_params: dict[str, float])`; `load_catalogue(path: Path | None = None) -> dict[str, ActionSpec]`, which raises `CatalogueError` naming the action code when an `auto` action touches `furnace_power`, `pouring` or `process_settings`.
- Produces: `Actor(role: Literal["owner", "supervisor", "operator", "system"], name: str)`; `ConstraintContext(plant: PlantConfig, now_ts: int, furnace_last_on_ts: dict[str, int], plan_kw_by_slot: list[float] | None)`; `Finding(action_code: str, target: str, source_type: str, source_id: int, params: ActionParams, expected_kwh_per_day: float, expected_inr_per_day: float, evidence: dict[str, float])`, with `finding_from_event(event_id: int, draft: WasteEventDraft) -> Finding` and `finding_from_health(health: MotorHealth) -> Finding`. Tasks 17 and 18 build `Finding` objects for A6 and A11.
- Produces: `CheckResult(name: str, passed: bool, message: str)`; `ConstraintReport(passed: bool, results: tuple[CheckResult, ...])`; `check_action(action: ActionSpec, params: ActionParams, ctx: ConstraintContext) -> ConstraintReport` with the four checks in `ARCHITECTURE.md` section 6.10.
- Produces: `append_event(conn, *, entity_type: str, entity_id: int, event_type: str, ts_sim: int, actor_role: str, actor_name: str, payload: dict[str, object]) -> int`.
- Produces: `RecStatus(StrEnum)` with the statuses in `ARCHITECTURE.md` section 6.10; `status_as_of(conn: Connection, rec_id: int, ts: int) -> RecStatus`; `decide(conn, rec_id: int, decision: Literal["approve", "reject", "later"], actor: Actor, ts: int, reason: str | None = None) -> RecStatus` (raises `InvalidTransition` or `ReasonRequired`); `mark_done(conn, rec_id: int, actor: Actor, ts: int) -> RecStatus`; `active_actions(conn: Connection, ts: int) -> dict[str, ActionParams]`.
- Produces: `recommend(conn, findings: Sequence[Finding], catalogue: dict[str, ActionSpec], ctx: ConstraintContext, ts: int) -> list[int]`.
- Produces: `GET /api/recommendations`, `GET /api/recommendations/{rec_id}`, `POST /api/recommendations/{rec_id}/decision`, `POST /api/recommendations/{rec_id}/done`, `GET /api/audit`. `InvalidTransition` maps to 409 and `ReasonRequired` to 422.

The autopilot applies `scripted_decisions` from `scenario_demo.yaml` while seeding, following `PRD.md` section 5 (including one "Decide later" before A5, the rejection on day 56, the 12-minute A3 on day 78 and the A11 revert on day 83).

- [ ] **Step 1: Write the failing tests.**
  - `test_catalogue_rejects_auto_furnace`: a catalogue where A3 has level `auto` raises `CatalogueError` whose message contains `A3`.
  - `test_safety_interlock`: an A8 change that would switch off both pumps 30 minutes after F1 ran fails with a message containing "cooling".
  - `test_demand_limit_check`: a plan above 1,187 kW in the 11:15 slot fails with a message containing "11:15".
  - `test_decide_flow`: proposed → approve → approved → `mark_done` → in_effect.
  - `test_reject_requires_reason`: rejecting without a reason raises `ReasonRequired`.
  - `test_double_approve`: a second approval raises `InvalidTransition`, and the log contains exactly one approval event.
  - `test_later_resurfaces`: "Decide later" at 10:00 gives `deferred` at 13:59 and `proposed` at 14:00.
  - `test_status_as_of`: approval at `t = 100` gives `proposed` at 99 and `approved` at 100.
  - `test_dedupe`: W-HOLD findings on two consecutive days give one open recommendation with updated evidence.
  - `test_actions_change_behaviour`: once A1 is in effect at `t`, `behaviour_at(ctx, t + 60)` has `leak_fraction == 0.10`.
  - `test_api_decision_409`: approving twice through the API returns 409 with a plain-language message.
- [ ] **Step 2: Run** `uv run pytest tests/workflow tests/api/test_recommendations.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the catalogue, constraint checks, event log, decisions, recommender, autopilot and routers.
- [ ] **Step 4: Run** the tests and the quality gate. Re-seed with `uv run urjanetra seed` and check that the story contains the decisions listed in `PRD.md` section 5.
- [ ] **Step 5: Commit** `feat(workflow): recommendations, constraint checks, approvals and event log`.

### Task 16: Alerts

**Owner:** Aman (copy by Rishabh and Shivansh). **Due:** Wed 4 Nov.

**Files:**
- Create: `backend/src/urjanetra/config/alerts/en.yaml`, `config/alerts/hi.yaml`, `domain/format.py`, `workflow/alerts.py`, `api/routers/alerts.py`
- Test: `backend/tests/workflow/test_alerts.py`, `backend/tests/domain/test_format.py`

**Interfaces:**
- Consumes: `decide`, `mark_done`, `status_as_of` (Task 15); events from Tasks 12–14.
- Produces: `format_inr(value: float) -> str` (whole rupees in Indian grouping); `format_number_in(value: float, decimals: int = 0) -> str`.
- Produces: `AlertRecord(id: int, alert_type: str, recipient_role: str, language: str, body: str)`; `DeliveryResult(delivered: bool, channel: str, detail: str)`; `ReplyOutcome`, one of `approved`, `rejected`, `deferred`, `done`, `cannot_do`, `help_requested`, `reason_needed` and `already_decided`.
- Produces: `render(alert_type: str, lang: Literal["en", "hi"], values: Mapping[str, object]) -> str` (raises `TemplateError` naming a missing placeholder); `AlertChannel` protocol with `send(alert: AlertRecord) -> DeliveryResult`; `MockChannel`; `create_alert(conn, *, alert_type: str, recipient_role: str, values: Mapping[str, object], ts: int, recommendation_id: int | None = None, event_id: int | None = None) -> int` (stores `values_json` so the preview can render either language); `handle_reply(conn, alert_id: int, code: Literal["1", "2", "3"], ts: int, reason: str | None = None) -> ReplyOutcome`.
- Produces: `GET /api/alerts` (with a `lang` parameter) and `POST /api/alerts/{alert_id}/reply`.

Templates start from the examples in `DESIGN.md` section 11 and cover the seven alert types in `ARCHITECTURE.md` section 6.11. A native speaker on the team reviews every Hindi template before this task is closed.

- [ ] **Step 1: Write the failing tests.**
  - `test_templates_match`: every key in `en.yaml` exists in `hi.yaml` with the same set of `{placeholders}`, and the reverse.
  - `test_format_inr`: 340000 → `₹3,40,000`; 1234567 → `₹12,34,567`; 70.4 → `₹70`.
  - `test_reply_approve_uses_same_path`: reply "1" to an approval alert gives the recommendation status `approved`, recorded through `decide`.
  - `test_reply_reject_needs_reason`: reply "2" without a reason returns the outcome `reason_needed` and does not change the status.
  - `test_reply_after_decided`: after an approval in the dashboard, reply "2" returns `already_decided` and the status stays `approved`.
  - `test_left_running_alert_timing`: on day 49, the operator alert for the sand plant has `sent_ts` at or before 06:30.
- [ ] **Step 2: Run** `uv run pytest tests/workflow/test_alerts.py tests/domain/test_format.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the formatting, templates, mock channel, reply handling and router.
- [ ] **Step 4: Run** the tests and the quality gate. Expected: PASS.
- [ ] **Step 5: Commit** `feat(workflow): English and Hindi alerts with replies`.

---

## M3 Optimise and verify

### Task 17: Melting scheduler

**Owner:** Shivansh. **Due:** Sat 7 Nov.

**Files:**
- Create: `backend/src/urjanetra/analytics/scheduler.py`, `api/routers/schedule.py`
- Modify: `backend/src/urjanetra/runtime/pipeline.py` (plan the next working day at 18:00, turn the plan into an A6 `Finding` and pass it to `recommend`)
- Test: `backend/tests/analytics/test_scheduler.py`

**Interfaces:**
- Consumes: `HeatSpec`, `FurnacePractice` (Task 3), tariff prices, `interval_15min` for the auxiliary forecast, `recommend` (Task 15).
- Produces: `FurnaceSpec(code: str, rated_kw: float, holding_kw: float)`; `ScheduleRequest(day: int, heats: list[HeatSpec], furnaces: list[FurnaceSpec], prices_inr_per_kwh: list[float], aux_forecast_kw: list[float], demand_limit_kw: float, mould_rate_t_per_slot: float, mould_store_t: float, mould_start_t: float, crew_max: dict[str, int], hold_target_min: float, melt_energy_kwh_per_t: dict[str, float], time_limit_s: int = 20)`.
- Produces: `PlannedHeat(heat_no: int, furnace: str, start_slot: int, melt_slots: int, hold_slots: int)`; `Margin(limit: str, value: float, smallest_margin: float, at_slot: int)`; `SchedulePlan(status: Literal["optimal", "feasible", "infeasible"], heats: list[PlannedHeat], cost_inr: float, peak_share: float, solar_share: float, normal_share: float, margins: list[Margin], explanation: str | None)`.
- Produces: `build_plan(req: ScheduleRequest) -> SchedulePlan`; `habit_plan(req: ScheduleRequest) -> SchedulePlan`; `explain_infeasible(req: ScheduleRequest) -> list[str]`.
- Produces: `GET /api/schedule/{date}` and `POST /api/schedule/{date}/optimise`.

The model is in `ARCHITECTURE.md` section 6.9. The mould store must end the day at its starting level.

- [ ] **Step 1: Write the failing tests.**
  - `test_every_heat_once`: each heat number appears exactly once in an optimal plan.
  - `test_no_overlap`: heat intervals on the same furnace never overlap.
  - `test_demand_limit`: furnace kW plus the auxiliary forecast is at most 1,187 kW in every slot.
  - `test_mould_store_bounds`: the store stays between 0 and 3.0 t, and the last slot equals the first.
  - `test_crew_limits`: at most 3 heats start in shift C.
  - `test_typical_day`: a typical day (11 heats, 10 t) gives `peak_share <= 0.12` and a cost below the habit plan.
  - `test_infeasible_named`: `demand_limit_kw = 500` gives status `infeasible` and an explanation that contains "demand limit".
  - `test_time_limit`: with `time_limit_s = 1` on a 14-heat day, `build_plan` returns within 3 seconds without raising.
  - `test_plan_replay` (marked `slow`): simulating day 32 with its approved plan never exceeds 1,187 kW in any slot.
- [ ] **Step 2: Run** `uv run pytest tests/analytics/test_scheduler.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the model with PuLP and CBC (`PULP_CBC_CMD(timeLimit=..., gapRel=0.005, msg=False)`), the habit plan, the infeasibility explanation (relax one constraint group at a time), the planning step and the router.
- [ ] **Step 4: Run** the tests and the quality gate. Re-seed and record the seed duration in the commit message.
- [ ] **Step 5: Commit** `feat(analytics): Time-of-Day melting scheduler`.

### Task 18: Verification (M&V) and guardrails

**Owner:** Divy. **Due:** Tue 10 Nov.

**Files:**
- Create: `backend/src/urjanetra/analytics/mv.py`, `api/routers/mv.py`
- Modify: `backend/src/urjanetra/runtime/pipeline.py` (daily verification; drift findings to the recommender)
- Test: `backend/tests/analytics/test_mv.py`

**Interfaces:**
- Consumes: `load_models`, `predict` (Task 11), `shift_kpis` (Task 10), `active_actions` and the event log (Task 15).
- Produces: `MvReferences(baseline_price_inr_per_kwh: dict[str, float], reject_rate_ref: float)`; `learn_mv_references(conn: Connection) -> MvReferences`.
- Produces: `MvDayRow(date: date, group: str, adjusted_baseline_kwh: float, actual_kwh: float, avoided_kwh: float, energy_saving_inr: float, tod_saving_inr: float, kg_co2_avoided: float, counted: bool)`; `verify_day(conn: Connection, day: int, models, refs: MvReferences) -> list[MvDayRow]`.
- Produces: `GuardrailState(StrEnum)` with `CHECKING`, `HOLDS`, `DRIFTS`, `NOT_APPLICABLE`; `GuardrailDay(date: date, output_ratio: float, reject_rate: float, state: GuardrailState, reasons: list[str])`; `guardrail_for_day(conn: Connection, day: int, refs: MvReferences) -> GuardrailDay`; `update_counted(conn: Connection, day: int) -> None`; `drift_finding(conn: Connection, day: int) -> Finding | None` (an A11 `Finding`, Task 15).
- Produces: `GET /api/mv/summary` and `GET /api/mv/days`.

The rules are in `ARCHITECTURE.md` section 6.12.

- [ ] **Step 1: Write the failing tests.**
  - `test_money_identity`: for every day, `energy_saving_inr + tod_saving_inr` equals adjusted-baseline cost minus actual cost within ₹0.01.
  - `test_checking_window`: a change on day 30 gives Checking on days 30, 31 and 32, and Holds on day 33.
  - `test_retroactive_counting`: days 30–32 become `counted = True` after day 33's Holds check.
  - `test_e5_drifts`: the first Drifts day comes no later than the 5th working day after the 12-minute target took effect; every day from that target taking effect until the revert took effect has `counted = False`; the state is Holds again within 4 working days after the revert.
  - `test_revert_target`: the drift finding on the first Drifts day proposes A11 for the 12-minute A3 action.
  - `test_r5_accuracy` (marked `slow`): over counted days in weeks 5–16, verified avoided kWh is within ±5% of the counterfactual minus the story on the same days.
- [ ] **Step 2: Run** `uv run pytest tests/analytics/test_mv.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the references, daily verification, guardrails, retroactive counting, drift findings and router.
- [ ] **Step 4: Run** the tests (including `-m slow`) and the quality gate. Expected: PASS.
- [ ] **Step 5: Commit** `feat(analytics): M&V, guardrails and revert proposals`.

### Task 19: Evaluation report

**Owner:** Shivansh (with Divy). **Due:** Thu 12 Nov.

**Files:**
- Create: `backend/src/urjanetra/eval/evaluate.py`, `eval/report.py`
- Modify: `backend/src/urjanetra/cli.py` (add `eval`)
- Test: `backend/tests/eval/test_evaluate.py`

**Interfaces:**
- Consumes: `story.sqlite`, `counterfactual.sqlite` and `truth_label`.
- Produces: `TargetResult(id: str, description: str, value: float, target: str, passed: bool)`; `EvalResults(seed: int, scenario: str, code_version: str, targets: list[TargetResult])`; `evaluate(data_dir: Path) -> EvalResults`; `write_report(results: EvalResults, out_dir: Path) -> tuple[Path, Path]`.
- Produces: CLI `urjanetra eval [--data data] [--out ../docs/results]`.

- [ ] **Step 1: Write the failing tests.**
  - `test_report_has_all_targets`: `results.json` contains R1–R7, each with `value`, `target` and `passed`.
  - `test_report_deterministic`: two runs produce byte-identical JSON.
  - `test_targets_pass` (marked `slow`): every target R1–R7 passes on seed 42.
- [ ] **Step 2: Run** `uv run pytest tests/eval -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the evaluation for R1–R7 as defined in `PRD.md` section 9. The Markdown report states the method, the seed, and that R7 follows from assumed savings.
- [ ] **Step 4: Run** the tests and the quality gate. If a target fails, find the cause in the code or the calibration; do not change the target.
- [ ] **Step 5: Commit** `feat(eval): results report for targets R1-R7`, including the generated `docs/results/` files.

---

## M4 Dashboard

### Task 20: Frontend foundation

**Owner:** Rishabh. **Due:** Wed 28 Oct.

**Files:**
- Create: `frontend/src/styles/tokens.css` (the `@theme` block from `DESIGN.md` section 4), `src/main.tsx`, `src/app/routes.tsx`, `src/app/AppShell.tsx`, `src/app/role.tsx`, `src/components/SimulatedNotice.tsx`, `src/components/RoleSwitcher.tsx`, `src/components/ProvenanceChip.tsx`, `src/lib/format.ts`, `src/api/client.ts`, `src/api/queries.ts`, `src/api/types.ts`
- Test: `frontend/src/lib/format.test.ts`, `frontend/src/app/AppShell.test.tsx`

**Interfaces:**
- Consumes: `src/api/schema.d.ts` (Task 9).
- Produces: `formatInr(value: number): string`, `formatInrCompact(value: number): string`, `formatKwh(value: number): string`, `formatSec(value: number | null): string`, `formatPct(fraction: number): string`, `formatPlantTime(ts: number): string`, `formatSimDay(day: number, total: number): string`.
- Produces: `type Role = "owner" | "supervisor" | "operator"`, `RoleProvider`, `useRole()`; the typed `apiGet` and `apiPost` helpers; query hooks `useSim()`, `usePlant()`. Every query key includes the simulated time.
- Produces: `src/api/types.ts`, which names the generated schema types used in Tasks 20–27 (for example `export type HeatDto = components["schemas"]["Heat"]`). Every `...Dto` name in those tasks refers to this file.

- [ ] **Step 1: Write the failing tests.**
  - `format.test.ts`: `formatInr(340000)` is `₹3,40,000`; `formatInrCompact(480000)` is `₹4.8 lakh`; `formatInrCompact(4_500_000_000)` is `₹450 crore`; `formatSec(null)` is `No production`; `formatPct(0.098)` is `9.8%`; `formatPlantTime` for 11 March 2026 09:05 UTC is `14:35`; `formatSimDay(66, 112)` is `Day 66 of 112`.
  - `AppShell.test.tsx`: the navigation shows Overview, Energy, Furnace, Approvals, Melting plan, Machines, Savings and Alerts in that order; the notice starts with "Simulated data." and has no close button.
- [ ] **Step 2: Run** `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement** the tokens, fonts (imported from the Fontsource packages), shell, routes, role switcher, notice, provenance chip, formatting helpers and API client.
- [ ] **Step 4: Run** the tests and the quality gate. In the browser, check the shell at 1280 px and 390 px. Check that tabular figures work in DM Sans and Sora (strings of 1s and 0s have equal width); if not, apply the fallback in `DESIGN.md` section 5 and note it there.
- [ ] **Step 5: Commit** `feat(web): app shell, tokens, formatting and API client`.

### Task 21: Day strip and tariff ribbon

**Owner:** Rishabh. **Due:** Fri 30 Oct.

**Files:**
- Create: `frontend/src/lib/dayStrip.ts`, `src/components/DayStrip.tsx`, `src/components/TariffRibbon.tsx`
- Test: `frontend/src/lib/dayStrip.test.ts`, `frontend/src/components/DayStrip.test.tsx`

**Interfaces:**
- Consumes: `GET /api/plant` (tariff segments) and `GET /api/heats`.
- Produces: `tariffSegments(slots: TariffSlotDto[]): Segment[]` with `{ startMin, endMin, slot, label }`; `heatBlocks(heats: HeatDto[], dayStartTs: number): Block[]` with `{ lane, x0Min, meltEndMin, x1Min, planned, label }`; `stripSummary(heats: HeatDto[], segments: Segment[], nowTs: number): string`; the `DayStrip` and `TariffRibbon` components.

- [ ] **Step 1: Write the failing tests.**
  - `tariffSegments`: six segments in order: normal 0–360, peak 360–540, solar 540–1020, normal 1020–1080, peak 1080–1320, normal 1320–1440.
  - `heatBlocks`: a heat starting at 09:30 with 52 minutes of melting and 15 of holding gives `x0Min 570`, `meltEndMin 622`, `x1Min 637`.
  - `stripSummary`: the fixture gives "Today: 7 heats done (2 in peak hours, 4 in solar hours, 1 in normal hours). 4 heats planned."
  - `DayStrip.test.tsx`: the strip's accessible name is the summary; planned heats render with the dashed style; with reduced motion the fill animation class is absent.
- [ ] **Step 2: Run** `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement** the geometry helpers and components as specified in `DESIGN.md` section 7.
- [ ] **Step 4: Run** the tests and the quality gate, and check the strip in the browser at 1280 px and 390 px (scrolls inside its container, opens centred on now).
- [ ] **Step 5: Commit** `feat(web): day strip and tariff ribbon`.

### Task 22: Overview page

**Owner:** Rishabh. **Due:** Mon 2 Nov (decision list and savings panel completed on Wed 11 Nov after Tasks 15 and 18).

**Files:**
- Create: `frontend/src/pages/OverviewPage.tsx`, `src/components/SummarySentence.tsx`, `src/components/SecRuler.tsx`, `src/lib/summary.ts`
- Test: `frontend/src/lib/summary.test.ts`, `frontend/src/pages/OverviewPage.test.tsx`

**Interfaces:**
- Consumes: `GET /api/kpis/summary`, `GET /api/recommendations`, `GET /api/mv/summary`.
- Produces: `summarySentence(summary: WeekSummaryDto): string`; `SecRuler` with props `{ min, max, baseline, target, current, norm?, band? }`.

- [ ] **Step 1: Write the failing tests.**
  - `summarySentence` with SEC 836, adjusted baseline 927 and guardrails holding: "This week the plant used 836 kWh per tonne of liquid metal, 9.8% below its adjusted baseline. Output and rejects held."
  - With guardrails drifting: the sentence ends "Rejects rose above the usual level, so this week's savings are not counted yet."
  - In the learning phase: "UrjaNetra is learning this plant's normal pattern (day 12 of 28). Recommendations start in week 5."
  - `OverviewPage.test.tsx`: loading placeholders, the empty decision state ("No decisions are waiting. New recommendations appear after each shift."), and the server error message from `DESIGN.md` section 11.
- [ ] **Step 2: Run** `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement** the page as in `DESIGN.md` section 8.1, including the owner view without decision buttons.
- [ ] **Step 4: Run** the tests and the quality gate, and check day 66 in the browser at 1280 px and 390 px.
- [ ] **Step 5: Commit** `feat(web): overview page`.

### Task 23: Approvals page

**Owner:** Rishabh (with Aman). **Due:** Fri 6 Nov.

**Files:**
- Create: `frontend/src/pages/ApprovalsPage.tsx`, `src/components/RecommendationRow.tsx`, `RecommendationDetail.tsx`, `ConstraintChecklist.tsx`, `DecisionDialog.tsx`, `EventHistory.tsx`, `Toast.tsx`
- Test: `frontend/src/pages/ApprovalsPage.test.tsx`, `frontend/src/components/DecisionDialog.test.tsx`

**Interfaces:**
- Consumes: the recommendation and audit endpoints (Task 15).
- Produces: a `useDecision()` mutation hook that invalidates recommendation, KPI and alert queries.

- [ ] **Step 1: Write the failing tests.**
  - Reject cannot be submitted until the reason field contains text.
  - Approve is disabled while its request is pending, so a double click sends one request.
  - In the Owner role there are no decision buttons, and the text "Only the supervisor can approve changes." is shown.
  - A 409 response shows "This recommendation was already approved by the Supervisor at 14:36. No change was made."
  - A blocked recommendation shows the failed limit with a cross and has no Approve button.
  - After approval the toast reads "Approved. The operator has been sent the instruction."
- [ ] **Step 2: Run** `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement** the page as in `DESIGN.md` section 8.4, including the approval feedback in section 13.
- [ ] **Step 4: Run** the tests and the quality gate, and approve and reject items on day 29 in the browser.
- [ ] **Step 5: Commit** `feat(web): approvals page and decision flow`.

### Task 24: Energy and Furnace pages

**Owner:** Rishabh. **Due:** Wed 4 Nov.

**Files:**
- Create: `frontend/src/charts/theme.ts`, `src/charts/useChart.ts`, `src/charts/options/loadStack.ts`, `src/charts/options/heatScatter.ts`, `src/pages/EnergyPage.tsx`, `src/pages/FurnacePage.tsx`
- Test: `frontend/src/charts/options/loadStack.test.ts`, `heatScatter.test.ts`

**Interfaces:**
- Produces: `useChart(options: EChartsCoreOption): RefObject<HTMLDivElement>`; `loadStackOptions(series: EnergySeriesDto, segments: Segment[], demandLimitKw: number): EChartsCoreOption`; `heatScatterOptions(heats: HeatDto[], targetMin: number, bestQuartileMin: number): EChartsCoreOption`.

- [ ] **Step 1: Write the failing tests.**
  - `loadStackOptions`: five stacked series in the order and colours of `DESIGN.md` section 4; tariff bands as `markArea` entries with the Peak band and Sun band colours; a demand limit line at 1,187; `sampling: "lttb"` on every series.
  - `heatScatterOptions`: a target line at 15 minutes and a best-quartile line; heats above target use the Brick outline.
- [ ] **Step 2: Run** `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement** the chart hook (import only the needed ECharts modules from `echarts/core`), the option builders and both pages with "Show as table" switches.
- [ ] **Step 4: Run** the tests and the quality gate, and check day 38 (the leak step at 14:20) in the browser.
- [ ] **Step 5: Commit** `feat(web): energy and furnace pages`.

### Task 25: Melting plan page

**Owner:** Rishabh (with Shivansh). **Due:** Tue 10 Nov.

**Files:**
- Create: `frontend/src/pages/MeltingPlanPage.tsx`, `src/components/PlanComparison.tsx`, `src/components/LimitMargins.tsx`
- Test: `frontend/src/pages/MeltingPlanPage.test.tsx`

**Interfaces:**
- Consumes: `GET /api/schedule/{date}` and the A6 recommendation for that plan (Tasks 15 and 17).

- [ ] **Step 1: Write the failing tests.**
  - Both day strips render, and the comparison table shows cost, peak share and solar share in Indian format.
  - An infeasible plan shows its explanation sentence and no approve button.
  - A plan with status `feasible` shows "This is the best plan found in 20 seconds. It meets every limit but may not be the cheapest possible."
  - The approve button reads "Approve plan for Thursday" for a Thursday plan.
- [ ] **Step 2: Run** `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement** the page as in `DESIGN.md` section 8.5.
- [ ] **Step 4: Run** the tests and the quality gate, and check the plan for day 32 in the browser.
- [ ] **Step 5: Commit** `feat(web): melting plan page`.

### Task 26: Machine health and Verified savings pages

**Owner:** Rishabh (with Divy). **Due:** Thu 12 Nov.

**Files:**
- Create: `frontend/src/pages/MachinesPage.tsx`, `src/components/MotorHealthRow.tsx`, `src/charts/options/vibrationTrend.ts`, `src/pages/SavingsPage.tsx`, `src/components/GuardrailTimeline.tsx`, `src/charts/options/mv.ts`
- Test: `frontend/src/charts/options/vibrationTrend.test.ts`, `mv.test.ts`, `frontend/src/components/GuardrailTimeline.test.tsx`, `MotorHealthRow.test.tsx`

**Interfaces:**
- Consumes: the machine endpoints (Task 14) and the M&V endpoints (Task 18).
- Produces: `vibrationTrendOptions(series: MotorSeriesDto, warn: number, alarm: number): EChartsCoreOption`; `mvOptions(days: MvDayDto[]): EChartsCoreOption`.

- [ ] **Step 1: Write the failing tests.**
  - `MotorHealthRow` on day 12 shows "Learning this motor's normal behaviour (day 12 of 28)."
  - `vibrationTrendOptions` has horizontal lines at 2.8 and 4.5 mm/s.
  - `mvOptions` marks days that are not counted with hatching and the label "Not counted".
  - Every `GuardrailTimeline` cell has its state word in its accessible name.
  - Savings totals use `formatInrCompact` and carry the "Verified in simulation" chip.
- [ ] **Step 2: Run** `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement** both pages as in `DESIGN.md` sections 8.6 and 8.7.
- [ ] **Step 4: Run** the tests and the quality gate, and check days 66, 90 and 112 in the browser.
- [ ] **Step 5: Commit** `feat(web): machine health and verified savings pages`.

### Task 27: Alerts preview and demo dock

**Owner:** Rishabh (with Aman). **Due:** Sat 7 Nov.

**Files:**
- Create: `frontend/src/pages/AlertsPage.tsx`, `src/components/ChatPreview.tsx`, `src/components/DemoDock.tsx`
- Test: `frontend/src/components/ChatPreview.test.tsx`, `DemoDock.test.tsx`

**Interfaces:**
- Consumes: the alert endpoints (Task 16) and the sim endpoints (Task 9).

- [ ] **Step 1: Write the failing tests.**
  - Hindi bubbles have `lang="hi"`.
  - An approval message shows the buttons "1 Approve", "2 Reject" and "3 Decide later"; pressing "1" sends `POST /api/alerts/{alert_id}/reply` with code "1".
  - Pressing "2" on an approval message asks for a reason before sending.
  - The text "This is a preview of the WhatsApp message. No real message was sent." is shown under the phone.
  - The dock's chapter menu lists the nine chapters in `DESIGN.md` section 9; choosing day 38 sends `POST /api/sim/seek` with `{"day": 38}`.
  - Reset opens a dialog with "Reset demo" and "Keep current state".
  - In Live mode the dock shows "+1 hour" and "+1 day".
- [ ] **Step 2: Run** `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement** the page and the dock as in `DESIGN.md` sections 8.8 and 9.
- [ ] **Step 4: Run** the tests and the quality gate, and play through every chapter in the browser.
- [ ] **Step 5: Commit** `feat(web): alerts preview and demo dock`.

---

## M5 Edge path (P1)

### Task 28: Emulated meters and edge gateway

**Owner:** Aman. **Due:** Mon 9 Nov.

**Files:**
- Create: `backend/src/urjanetra/config/meter_map.yaml`, `edge/registers.py`, `edge/modbus_meter.py`, `edge/outbox.py`, `edge/gateway.py`
- Test: `backend/tests/edge/test_registers.py`, `test_outbox.py`, `test_gateway.py`

**Interfaces:**
- Consumes: `IngestBatch` (Task 6).
- Produces: `encode_float32(value: float) -> tuple[int, int]`; `decode_float32(registers: Sequence[int]) -> float`; `OutboxItem(id: int, created_ts: int, payload: bytes)`; `Outbox(path: Path)` with `append(batch: IngestBatch) -> int`, `oldest(limit: int) -> list[OutboxItem]`, `remove(ids: Sequence[int]) -> None`; `Gateway(meters, outbox, publisher, alarms)` with `poll_once(ts: int) -> None` and `flush() -> int`.

- [ ] **Step 1: Add dependencies** with `uv add pymodbus paho-mqtt` (approved in `ARCHITECTURE.md` section 5).
- [ ] **Step 2: Write the failing tests.**
  - `test_float32_roundtrip`: 31.4 survives encoding and decoding within 1e-5.
  - `test_outbox_keeps_on_failure`: when the publisher raises `ConnectionError`, items stay in the outbox in their original order.
  - `test_flush_in_order`: after reconnecting, batches are sent oldest first and removed only after acknowledgement.
  - `test_local_alarm_offline`: with the publisher down, a loaded compressor during a break records a local alarm.
- [ ] **Step 3: Run** `uv run pytest tests/edge -q`. Expected: FAIL.
- [ ] **Step 4: Implement** the register helpers, emulated meter, outbox and gateway.
- [ ] **Step 5: Run** the tests and the quality gate, then commit `feat(edge): emulated Modbus meters and gateway with outbox`.

### Task 29: MQTT transport and Docker Compose

**Owner:** Aman. **Due:** Thu 12 Nov.

**Files:**
- Create: `backend/src/urjanetra/edge/mqtt_publisher.py`, `edge/plant_process.py`, `ingest/mqtt_subscriber.py`, `deploy/compose.yaml`, `deploy/mosquitto.conf`, `docs/submission/edge-demo.md`
- Test: `backend/tests/ingest/test_mqtt_subscriber.py`, `backend/tests/edge/test_end_to_end.py` (marked `integration`)

**Interfaces:**
- Consumes: `Gateway` (Task 28), `ingest` (Task 7).
- Produces: `MqttPublisher(url: str, topic: str)` implementing the gateway's publisher protocol; `handle_message(conn: Connection, payload: bytes) -> IngestResult`; Compose services `app`, `mosquitto`, `plant` and `edge`.

- [ ] **Step 1: Write the failing tests.**
  - `test_subscriber_ingests_batch`: a JSON batch payload is ingested and returns the inserted count.
  - `test_duplicate_batches_ignored`: the same payload twice inserts once.
  - `test_end_to_end` (integration, runs with Compose): 10 simulated minutes are published, the broker stops for 2 minutes and restarts, and the database ends with every minute exactly once.
- [ ] **Step 2: Run** `uv run pytest tests/ingest/test_mqtt_subscriber.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the publisher, subscriber, plant process and Compose files, and write the step-by-step offline demo in `edge-demo.md`.
- [ ] **Step 4: Run** the unit tests, then `docker compose -f deploy/compose.yaml up` and the integration test. Expected: PASS.
- [ ] **Step 5: Commit** `feat(edge): MQTT transport and Docker Compose demo`.

---

## M6 Ship

### Task 30: Container and hosted demo

**Owner:** Aman. **Due:** Mon 16 Nov.

**Files:**
- Create: `deploy/Dockerfile`, `.dockerignore`, `deploy/hf-space/README.md` (Space settings: `sdk: docker`, `app_port: 7860`)
- Modify: `backend/src/urjanetra/api/app.py` (copy `story.sqlite` to `runtime.sqlite` at start-up; set the clock to the scenario's landing day)
- Test: `backend/tests/api/test_startup.py`

- [ ] **Step 1: Write the failing test** `test_startup_copies_seed`: creating the app copies `story.sqlite` to `runtime.sqlite` and `GET /api/sim` returns day 66.
- [ ] **Step 2: Run** `uv run pytest tests/api/test_startup.py -q`. Expected: FAIL. Implement the start-up behaviour and run again. Expected: PASS.
- [ ] **Step 3: Build** the multi-stage image: Node builds `frontend/dist`; the Python stage installs the backend with `uv sync --frozen`, copies `dist`, runs `urjanetra seed` and starts `uvicorn urjanetra.api.app:app --host 0.0.0.0 --port 7860`. Run `docker build -f deploy/Dockerfile -t urjanetra .` and `docker run -p 7860:7860 urjanetra`, then open `http://localhost:7860` and check Overview on day 66, a chapter jump and Reset demo.
- [ ] **Step 4: Deploy** to the team's Hugging Face Space and open the public URL in a private browser window. Add the URL to `README.md`.
- [ ] **Step 5: Commit** `chore(deploy): container and Hugging Face Space`.

### Task 31: Twilio WhatsApp sandbox (P1)

**Owner:** Aman. **Due:** Tue 17 Nov.

**Files:**
- Create: `backend/src/urjanetra/workflow/channels/twilio.py`, `api/routers/webhooks.py`
- Test: `backend/tests/workflow/test_twilio_channel.py`, `backend/tests/api/test_webhooks.py`

**Interfaces:**
- Consumes: `AlertChannel`, `handle_reply` (Task 16).
- Produces: `TwilioChannel(settings: Settings)` implementing `AlertChannel`; `POST /api/webhooks/twilio`.

- [ ] **Step 1: Add the dependency** with `uv add twilio` (approved).
- [ ] **Step 2: Write the failing tests.**
  - A webhook request with an invalid `X-Twilio-Signature` returns 403.
  - A valid request with body "1" approves the linked recommendation.
  - With `URJANETRA_ALERT_CHANNEL` unset, alerts use `MockChannel`.
  - Outbound messages go only to numbers in `ALERT_TEST_RECIPIENTS`.
- [ ] **Step 3: Run** `uv run pytest tests/workflow/test_twilio_channel.py tests/api/test_webhooks.py -q`. Expected: FAIL. Implement with `twilio.request_validator.RequestValidator`, then run again. Expected: PASS.
- [ ] **Step 4: Test** with a real team phone that has joined the sandbox, in Live mode on the hosted demo.
- [ ] **Step 5: Commit** `feat(alerts): Twilio WhatsApp sandbox channel`.

### Task 32: Results freeze and submission package

**Owner:** Shivansh (whole team). **Due:** Sat 21 Nov.

**Files:**
- Create: `docs/diagrams/architecture.mmd`, `docs/diagrams/loop.mmd` (copied from `ARCHITECTURE.md` sections 3 and 4) and their PNG and PDF exports
- Create: `docs/submission/video-script.md`, `docs/submission/phase2-answers.md`, `docs/submission/screenshots/`

- [ ] **Step 1: Freeze code** on Tue 17 Nov at 18:00. After that, only bug fixes are merged.
- [ ] **Step 2: Freeze results.** Run `uv run urjanetra seed` and `uv run urjanetra eval`, commit `docs/results/`, and use only these numbers in the deck, video and form.
- [ ] **Step 3: Export diagrams** with `npx -p @mermaid-js/mermaid-cli mmdc -i docs/diagrams/architecture.mmd -o docs/diagrams/architecture.png` (and `.pdf`), and the same for `loop.mmd`. Check that the text is readable at 100% zoom.
- [ ] **Step 4: Capture screenshots** in the states listed in `DESIGN.md` section 12 and zip them as `UrjaNetra_screenshots.zip`. Check that every image shows the "Simulated data" notice. Capture them by hand, or with a Playwright script if there is time (`npm i -D @playwright/test` is approved).
- [ ] **Step 5: Record the video** (Wed 18 – Thu 19 Nov) from `video-script.md`: at most 4 minutes 30 seconds, following the chapters, saying in the first 20 seconds that all data is simulated. Upload it to YouTube as unlisted and test the link in a private window.
- [ ] **Step 6: Update the deck** to at most 15 slides: fix the SEC definition on slides 4 and 12 (`DECISIONS.md` D03), add a "Simulated" column to slide 10, and add up to three prototype slides (what we built, results R1–R7, demo and repository links). Export a PDF with fonts embedded.
- [ ] **Step 7: Draft the form answers** in `phase2-answers.md` from the sources in `PRD.md` section 11, and have every team member review them.
- [ ] **Step 8: Final checks.** Make the repository public with `gh repo edit lucifer-135/urjanetra --visibility public --accept-visibility-change-consequences` and open it in a private window. The live link works in a private window. The README has the demo link, video link, setup steps and the statement that all data is simulated. `git grep -n "AUTH_TOKEN="` finds no values. CI passes on `main`.
- [ ] **Step 9: Submit** on Sat 21 Nov and save a screenshot of the confirmation.

### Task 33: Carbon report, printable reports and hash-chained log (P1)

**Owner:** Divy (with Rishabh). **Due:** Sat 14 Nov, only if every P0 task owned by Divy is done.

**Files:**
- Create: `backend/src/urjanetra/analytics/carbon.py`, `api/routers/export.py`, `frontend/src/pages/CarbonReportPage.tsx`, `frontend/src/pages/SavingsReportPage.tsx`, `frontend/src/styles/print.css`
- Modify: `backend/src/urjanetra/workflow/events.py` (add `prev_hash` and `hash`)
- Test: `backend/tests/analytics/test_carbon.py`, `backend/tests/workflow/test_hash_chain.py`, `frontend/src/pages/CarbonReportPage.test.tsx`

**Interfaces:**
- Produces: `scope2_kg(kwh: float) -> float`; `CarbonSummary(period: str, scope1_kg: float, scope2_kg: float, kg_per_t: float)`; `carbon_summary(conn: Connection, from_day: int, to_day: int, diesel_litres: float = 0.0) -> CarbonSummary`; `verify_chain(conn: Connection) -> bool`; `GET /api/export/{report}.csv`.

- [ ] **Step 1: Write the failing tests.**
  - `test_scope2`: 1,000 kWh gives 727 kg.
  - `test_month_intensity`: days 1–28 give 675 ± 20 kg CO₂ per tonne.
  - `test_hash_chain`: `verify_chain` is True after seeding and False after one event's payload is edited directly in the database.
  - The carbon report page renders the Scope 2 total, the kg per tonne trend and the provenance chip, and print styles hide the navigation and the demo dock.
- [ ] **Step 2: Run** the new backend and frontend tests. Expected: FAIL.
- [ ] **Step 3: Implement** the carbon summary, CSV export, hash chain and printable report pages.
- [ ] **Step 4: Run** the tests and both quality gates. Expected: PASS.
- [ ] **Step 5: Commit** `feat(reports): carbon report, printable pages and hash-chained log`.

P2 features (F19–F24 in `PRD.md`) get tasks only after every P0 and P1 task is done.

---

## Spec coverage

| PRD feature | Tasks |
|---|---|
| F1 Simulated foundry | 3, 4, 5, 6 |
| F2 Data pipeline and sim clock | 7, 8, 9 |
| F3 KPIs | 10 |
| F4 Baseline and SEC model | 11 |
| F5 Waste detection | 12, 13 |
| F6 Machine health | 14 |
| F7 Recommendations and approvals | 15, 23 |
| F8 Alerts | 16, 27 |
| F9 Melting plan | 17, 25 |
| F10 M&V and guardrails | 18, 26 |
| F11 Dashboard | 20–27 |
| F12 Demo controls | 9, 27 |
| F13 Evaluation report | 19 |
| F14 Hosted demo | 30 |
| F15 Edge path (P1) | 28, 29 |
| F16 Real WhatsApp (P1) | 31 |
| F17 and F18 Reports and carbon ledger (P1) | 33 |
| Submission items (`PRD.md` section 11) | 32 |
