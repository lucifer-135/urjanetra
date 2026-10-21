# Decisions: UrjaNetra Phase 2 prototype

This document records the important technical decisions for the prototype and the reasons for them. Each decision has a status:

- **Accepted:** it follows from the idea-phase deck or `HANDOFF.md`, or it carries little risk.
- **Proposed:** it is a real trade-off. The team should confirm it before Task 1 in `PLAN.md` starts. Once confirmed, change the status to Accepted and add the date.

To change a decision later, add a new entry that replaces the old one, and mark the old one "Replaced by Dxx". Do not edit history.

| ID | Decision | Status |
|---|---|---|
| D01 | Build a software-only prototype on a simulated foundry | Accepted |
| D02 | Use a deterministic simulator with common random numbers and a separate answer key | Accepted |
| D03 | Use tonnes of liquid metal as the SEC denominator for the headline metric | Accepted |
| D04 | Store 1-minute readings and build 15-minute rollups | Accepted |
| D05 | Build the backend with Python 3.12, FastAPI and Pydantic | Accepted |
| D06 | Store data in SQLite through SQLAlchemy 2.0 Core | Accepted |
| D07 | Use classical ML and mixed-integer optimisation, not deep learning | Accepted |
| D08 | Fit one shift-level baseline model per load group and freeze it after week 4 | Accepted |
| D09 | Detect waste with engineering rules plus an anomaly detector | Accepted |
| D10 | Score machine health against each motor's own healthy period | Accepted |
| D11 | Plan melting with a mixed-integer model that includes the mould store | Accepted |
| D12 | Keep people in control with approval levels and constraint checks in code | Accepted |
| D13 | Make the event log the source of truth for every status | Accepted |
| D14 | Verify savings against an adjusted baseline, with guardrails, and check the method against the counterfactual run | Accepted |
| D15 | Use no large language model in the prototype | Accepted |
| D16 | Send alerts from fixed English and Hindi templates; preview in the app; Twilio sandbox optional | Accepted |
| D17 | Build the frontend with React 19, TypeScript, Vite, React Router and TanStack Query | Accepted |
| D18 | Style with Tailwind CSS 4 tokens and chart with Apache ECharts | Accepted |
| D19 | Generate frontend API types from the backend OpenAPI schema | Accepted |
| D20 | Host the demo as one Docker container on Hugging Face Spaces | Accepted |
| D21 | Build the edge path with emulated Modbus meters and MQTT, locally only (P1) | Accepted |
| D22 | Use one repository with uv, npm and standard linters, type checkers and test runners | Accepted |
| D23 | Store time in UTC and use Asia/Kolkata plant time for shifts and tariffs | Accepted |
| D24 | Label the provenance of every number and show a "Simulated data" notice everywhere | Accepted |
| D25 | Use a role switcher instead of a login | Accepted |
| D26 | Make reports printable HTML pages instead of using a PDF library | Accepted |

---

## D01. Build a software-only prototype on a simulated foundry

- **Status:** Accepted (deck slide 11, `HANDOFF.md` section 8).
- **Context:** The brief says no hardware build is needed. We have no access to a real foundry's data before the Phase 2 deadline, and the team has about four weeks.
- **Decision:** Build software only. A simulator stands in for the factory, the meters and the production log. A bench meter (F19) remains an optional stretch goal.
- **Why:** A simulator lets us create every situation the demo needs, including faults and a quality drop, in a repeatable way. It also gives an answer key, so we can measure how well detection and verification work, which real data could not give us.
- **Alternatives considered:** A public industrial dataset (for example the UCI steel industry energy dataset) has real load data but no production tonnes, heats or labelled faults, so it cannot test SEC or M&V. Waiting for pilot data is not possible within Phase 2.
- **Consequences:** Every result is a simulation result and must be labelled that way (D24). The size of each saving is an input taken from the deck's assumptions, so the headline result (R7) is a calibration check, not evidence of real savings.

## D02. Use a deterministic simulator with common random numbers and a separate answer key

- **Status:** Accepted.
- **Context:** Results must be reproducible, and the evaluation needs to know the true effect of decisions.
- **Decision:** The simulator is seeded (default seed 42). Each random stream (production, weather, heat practice, meter noise for each channel, events) uses its own generator built from `[seed, day_index, stream_id]`. Plant, tariff, scenario and action definitions live in YAML files validated by Pydantic. True losses, events and action effects go to `truth_label`, which only the simulator writes and only the evaluation reads.
- **Why:** Separate streams mean that a decision cannot change the production plan, the weather or the meter noise. The story run and the counterfactual run then differ only by the effect of the decisions, which gives a clean "true saving" to compare with the M&V result. Keeping the answer key away from the models stops us from fooling ourselves.
- **Alternatives considered:** One global random generator is simpler, but any change in decisions would shift every later random draw, so the two runs would not be comparable.
- **Consequences:** A test fails if any model, workflow, runtime or API module mentions `truth_`. Developers must add a new stream id when they add a new kind of randomness.

## D03. Use tonnes of liquid metal as the SEC denominator for the headline metric

- **Status:** Accepted on 21 Oct 2026. This needs a deck change.
- **Context:** Deck slide 4 defines SEC as kWh ÷ tonnes of good output (castings that pass inspection), and slide 12 says "SEC per good tonne". However, slides 9 and 10 compute 928 and 830 kWh per tonne of **liquid metal**, and the furnace norm of 620 kWh/t is also per tonne melted. A judge could notice this mismatch.
- **Decision:** The headline metric is **plant SEC = total plant kWh ÷ tonnes of liquid metal tapped**. The prototype also shows furnace SEC (furnace kWh ÷ liquid tonnes) and **energy per good tonne** (total kWh ÷ tonnes of castings that passed inspection). The rejection rate is a guardrail.
- **Why:** This keeps every number in the deck valid, stays comparable with published furnace norms, and can be computed for every heat. Good-casting weight depends on yield and product mix and is known only after inspection.
- **Alternatives considered:** Using good tonnes for the headline would change every deck number (928 would become about 1,490 kWh/t with 65% yield and 4% rejects) and would mix energy performance with casting yield.
- **Consequences:** Update the SEC definition on slide 4 to "kWh used ÷ tonnes of liquid metal produced; rejects are tracked separately as a guardrail", and change "per good tonne" on slide 12.

## D04. Store 1-minute readings and build 15-minute rollups

- **Status:** Accepted (deck slides 6, 7 and 12 promise 1-minute data).
- **Decision:** The simulator produces 1-minute power for each metered channel. Ingestion stores the raw minutes and builds 15-minute intervals tagged with their tariff slot, plus shift totals. Motor tags report every 10 minutes.
- **Why:** 1-minute data supports alerts within minutes (for example a compressor left on in a break). Indian demand and Time-of-Day billing work on 15-minute intervals, so the scheduler and cost calculations use those. 112 days × 8 channels × 1,440 minutes is about 1.3 million rows, which SQLite handles easily.
- **Alternatives considered:** 15-minute data only would be smaller but would break the deck's promise of real-time visibility and slow down "left running" alerts.
- **Consequences:** APIs downsample long ranges (hourly or daily) so charts stay fast.

## D05. Build the backend with Python 3.12, FastAPI and Pydantic

- **Status:** Accepted on 21 Oct 2026.
- **Decision:** Python 3.12 (installed and pinned by uv), FastAPI with Uvicorn, Pydantic v2 for request models and configuration, and pydantic-settings for environment variables.
- **Why:** The ML, statistics and optimisation work (pandas, scikit-learn, PuLP) is all in Python, so one language covers the simulator, the models and the API. FastAPI gives typed request validation and an OpenAPI schema that the frontend can generate types from (D19). Python 3.12 has the widest support for scientific packages; the machine's default Python 3.14 is newer than we need, and uv installs 3.12 alongside it.
- **Alternatives considered:** Django is heavier than this API needs. Flask has no built-in typed schemas or OpenAPI. A Node.js backend would split the codebase from the ML libraries.
- **Consequences:** CPU-heavy work (seeding, scheduling) runs inside the API process. That is acceptable for one plant and a demo, but production would move it to background workers.

## D06. Store data in SQLite through SQLAlchemy 2.0 Core

- **Status:** Accepted on 21 Oct 2026.
- **Decision:** One SQLite file in WAL mode, with tables defined using SQLAlchemy 2.0 Core (not the ORM). Time-series tables use composite primary keys and `WITHOUT ROWID`.
- **Why:** SQLite needs no server, so the seeded story can be baked into the Docker image and reset by copying a file. Core keeps bulk inserts fast and the SQL easy to read. Most of our data is time series, where an ORM adds little.
- **Alternatives considered:** PostgreSQL with TimescaleDB is the production target but needs a server on the free host. DuckDB is excellent for analytics but less suited to the many small transactional writes of the approval workflow. Parquet files would need a second store for workflow state.
- **Consequences:** Only one writer at a time, which is fine for one plant. Moving to PostgreSQL later mainly means changing the engine URL and a few SQLite-specific statements such as `ON CONFLICT DO NOTHING`, which PostgreSQL also supports.

## D07. Use classical ML and mixed-integer optimisation, not deep learning

- **Status:** Accepted on 21 Oct 2026.
- **Decision:** scikit-learn `LinearRegression` for baselines and `IsolationForest` for anomaly detection, robust statistics for machine health, and PuLP with the bundled CBC solver for the melting scheduler.
- **Why:** Four weeks of baseline data is too little for deep models. Supervisors, auditors and lenders need to understand why a number changed, and linear models and rules can be explained in one sentence. Everything runs on a free CPU host. These methods are exactly the ones named on deck slide 7.
- **Alternatives considered:** statsmodels gives richer regression statistics but is another dependency; we compute CV(RMSE) and NMBE ourselves. LSTM or gradient-boosting models could fit more closely but would be harder to explain and easy to overfit. OR-Tools CP-SAT is a strong alternative solver; PuLP is simpler to read for a standard mixed-integer model.
- **Consequences:** We describe the prototype as "machine learning and optimisation", not "deep learning". The solver can be swapped (for example to HiGHS) through PuLP without changing the model code.

## D08. Fit one shift-level baseline model per load group and freeze it after week 4

- **Status:** Accepted on 21 Oct 2026.
- **Decision:** Fit an ordinary least-squares model for each load group (furnace, compressed air, sand plant and fettling, cooling pumps, lighting and misc) on all shifts in days 1–28, with the features in `ARCHITECTURE.md` section 6.6. The plant baseline is the sum of the group models. The models are frozen at the end of day 28.
- **Why:** Deck slide 7 describes a multivariate regression of energy against production, product mix and temperature for each shift. Separate group models let us verify each row of deck slide 9 on its own. Freezing the models stops the baseline from slowly learning the improvements, which would hide the savings. This follows the energy-baseline approach of ISO 50006 and the avoided-energy approach of IPMVP.
- **Alternatives considered:** A single plant-level model gives less insight. Daily models are smoother but do not match the deck's per-shift promise. Retraining every week would absorb the savings into the baseline.
- **Consequences:** If a real plant changes its product mix a lot, the baseline would need a documented adjustment. The prototype's scenario keeps the mix within the baseline range.

## D09. Detect waste with engineering rules plus an anomaly detector

- **Status:** Accepted (deck slide 7: "Rules plus anomaly detection on load profiles").
- **Decision:** Nine engineering rules find the known losses (`ARCHITECTURE.md` section 6.7). One Isolation Forest per channel, trained on days 1–28, finds unusual loads that no rule describes.
- **Why:** An anomaly detector learns the plant's normal behaviour, and losses that exist from day 1 are part of that normal behaviour, so it cannot flag them. Rules based on engineering knowledge and the plant's own best performance (for example its best-quartile holding time) can. New problems such as a ruptured hose are what the anomaly detector is good at.
- **Alternatives considered:** Rules alone would miss new kinds of faults. Anomaly detection alone would miss the chronic losses that make up most of the saving.
- **Consequences:** During weeks 1–4 only the basic alarms (W-AIR-BREAK and W-IDLE) run, at Inform level, as deck slide 5 describes.

## D10. Score machine health against each motor's own healthy period

- **Status:** Accepted (deck slides 7 and 9: "health score 0–100" and "days to threshold").
- **Decision:** Compare each motor's daily vibration, temperature above ambient and power with the median and scaled MAD of its own first 4 weeks. Convert the largest robust z-score into a health score from 0 to 100, and fit a 7-day trend line to estimate days until the alarm level. Default levels follow the ISO 10816-3 zones for group 2 machines on rigid foundations (warning 2.8 mm/s, alarm 4.5 mm/s) and are configurable.
- **Why:** SME plants have no history of failures to train a classifier, so comparing a motor with its own healthy behaviour is the practical approach. The median and MAD are not thrown off by a few bad readings. A trend line gives maintenance teams the "days left" they need to plan a repair.
- **Alternatives considered:** Machine-learning failure classifiers need labelled failures. A fixed vibration threshold alone gives no early warning.
- **Consequences:** The levels must be confirmed for each real machine class. F20 (P2) would check the method on a public run-to-failure bearing dataset.

## D11. Plan melting with a mixed-integer model that includes the mould store

- **Status:** Accepted (deck slide 7: "Constraint scheduling (mixed-integer)").
- **Decision:** Plan each working day on 96 slots of 15 minutes. Choose heat start times and furnaces to minimise energy cost subject to: every heat once, one heat per furnace at a time, the demand limit, the mould store (moulds are made at a steady rate and wait for metal), and crew limits per shift. Solve with CBC, with a 20-second limit. The result is a plan for the supervisor to approve, never a control signal.
- **Why:** The mould store is the real reason a foundry cannot move all melting into solar hours: moulds made at night must wait for metal, and the store has limited space. Modelling it makes the plan realistic and explains why some peak-hour melting may remain. A mixed-integer model also proves that every hard limit holds, and it can name the limit that makes a day impossible.
- **Alternatives considered:** A greedy rule ("melt as much as possible in solar hours") is simpler but cannot guarantee the demand limit or the mould store, and cannot explain infeasibility.
- **Consequences:** The scheduler's result may differ from the deck's assumed split (10% peak, 55% solar). The deck must then show the simulated figure next to the projected one.

## D12. Keep people in control with approval levels and constraint checks in code

- **Status:** Accepted (deck slide 8).
- **Decision:** Every recommendation passes four constraint checks (chemistry and tapping temperature, due dates and shift plan, demand limit and capacity, safety interlocks) before anyone sees it. Approval levels are Inform, Approve (the default) and Auto, pre-approved. The action catalogue fails to load if an action that touches furnace power, pouring or process settings has the Auto level, and a runtime check and a test enforce the same rule.
- **Why:** Plant owners fear that saving energy will cost output, quality or safety. Enforcing the rules in code, rather than only describing them on a slide, is what makes the promise credible.
- **Alternatives considered:** Letting the optimiser act directly on non-critical loads without a pre-approved rule would be faster but would break the deck's promise.
- **Consequences:** Auto actions in the prototype switch a simulated relay. A real plant would need a relay or contactor output, which is not yet in the kit list (`HANDOFF.md` section 7, item 7).

## D13. Make the event log the source of truth for every status

- **Status:** Accepted on 21 Oct 2026.
- **Decision:** Every status change (proposed, approved, rejected, deferred, done, verified, drifting, reverted) is appended to `event_log` with simulated time, wall-clock time, role, name, reason and payload. The status of a recommendation at time `t` is the latest status event at or before `t`. In F18 (P1) each event also stores a hash of the previous event.
- **Why:** The audit trail and the screen cannot disagree, because the screen is computed from the trail. The same design lets Story mode show any past day correctly. Lenders and buyers (deck slide 11) need a record of who changed what and when.
- **Alternatives considered:** A status column updated in place, plus a separate audit table, is more familiar but gives two sources that can drift apart, and Story mode would still need history.
- **Consequences:** Queries for current status need an index on (`entity_type`, `entity_id`, `ts_sim`). Status logic lives in one function, `status_as_of()`.

## D14. Verify savings against an adjusted baseline, with guardrails, and check the method against the counterfactual run

- **Status:** Accepted (deck slides 4, 5, 8 and 10).
- **Decision:** Daily avoided energy = adjusted baseline − actual energy, for each load group. ₹ savings are split into energy savings and Time-of-Day savings. Guardrails over the last 5 working days require output of at least 98% of plan and a rejection rate no more than 1.0 percentage point above the days 1–28 average. After any change, the state is Checking for 3 working days. Savings count only on Holds days; Checking days are counted once their check returns Holds. The evaluation compares verified savings with the true savings from the counterfactual run (target R5).
- **Why:** A simple before-and-after comparison would mix the effect of our changes with changes in production and weather. The guardrails turn "savings never cost output or quality" into a rule that the software applies. The counterfactual check measures how accurate our verification is, which only a simulation can do.
- **Alternatives considered:** Counting Checking days immediately would show savings sooner but could count a saving that later fails a guardrail. Never counting Checking days would understate real savings.
- **Consequences:** The guardrail limits are team assumptions (`PRD.md` question Q3) and should be reviewed with a foundry expert before the pilot.

## D15. Use no large language model in the prototype

- **Status:** Accepted on 21 Oct 2026.
- **Decision:** No large language model is used for detection, recommendations, alerts or reports. All messages come from fixed templates.
- **Why:** Operator instructions are safety-relevant and contain numbers. Templates are predictable, can be reviewed by a native speaker, work offline and cost nothing to run. The deck's AI claims (regression, anomaly detection, health scoring and mixed-integer scheduling) are already met by explainable methods.
- **Alternatives considered:** An LLM could write friendlier messages or answer questions such as "Why did SEC rise yesterday?", but it could also state wrong numbers, and it would need a paid API and an internet connection.
- **Consequences:** After the pilot, an LLM could draft a weekly owner summary that a person reviews before sending. That is out of scope for Phase 2.

## D16. Send alerts from fixed English and Hindi templates; preview in the app; Twilio sandbox optional

- **Status:** Accepted on 21 Oct 2026.
- **Decision:** Alert templates live in `config/alerts/en.yaml` and `config/alerts/hi.yaml` with identical keys and placeholders. By default, alerts go to a mock channel that the Alerts screen shows as a WhatsApp-style preview with reply buttons. If F16 ships, a Twilio WhatsApp Sandbox channel sends selected alerts to registered team phones and receives replies through a signature-checked webhook.
- **Why:** The preview works for every visitor of the hosted demo without anyone joining a sandbox. A real phone receiving and answering a message is a strong moment for the video. Twilio's sandbox needs no business verification.
- **Alternatives considered:** Meta's WhatsApp Cloud API test number is free but limits recipients and requires approved templates for messages the business starts, and its test tokens expire. SMS has no reply buttons and is less familiar to operators than WhatsApp.
- **Consequences:** Hindi is limited to alert messages; the dashboard, reports and all other text are English only. Production would use the WhatsApp Business Platform with approved utility templates, through Meta or an Indian business solution provider. The preview must not copy WhatsApp's logo or trademarks (`DESIGN.md`).

## D17. Build the frontend with React 19, TypeScript, Vite, React Router and TanStack Query

- **Status:** Accepted on 21 Oct 2026.
- **Decision:** A single-page app built with Vite, React 19 and strict TypeScript, using React Router 7 for screens and TanStack Query 5 for server data. FastAPI serves the built files.
- **Why:** The approval flow, the phone preview, the demo dock and the day strip need full control over interaction and layout. React has the largest ecosystem and the best support from coding assistants. TanStack Query handles caching and refetching when the sim clock moves.
- **Alternatives considered:** Streamlit or Dash would be faster to start but look generic and make the approval flow and phone preview hard to build. Next.js adds a server we do not need. Vue or Svelte would work, but React is more familiar to the team.
- **Consequences:** No server-side rendering. All data comes from the REST API.

## D18. Style with Tailwind CSS 4 tokens and chart with Apache ECharts

- **Status:** Accepted on 21 Oct 2026.
- **Decision:** Tailwind CSS 4 with the colour, type and radius tokens from `DESIGN.md` defined in `@theme`. Apache ECharts with the canvas renderer for charts. Radix UI primitives for the dialog, tabs and tooltips. lucide-react for icons. Fontsource packages for Sora, DM Sans and Noto Sans Devanagari.
- **Why:** Tokens in one place keep the design consistent. ECharts draws long 1-minute and 15-minute series smoothly on canvas, has `markArea` for tariff bands and custom series for heat timelines. Radix handles focus and keyboard behaviour correctly. Self-hosted fonts keep the demo working without external font servers.
- **Alternatives considered:** Recharts uses SVG and slows down with the tens of thousands of points in a week of 1-minute data. A full component kit such as shadcn/ui would speed up layout but tends to produce a generic look. Loading fonts from the Google Fonts CDN adds an external dependency at runtime.
- **Consequences:** ECharts is imported module by module from `echarts/core` to keep the bundle small. A small in-house `useChart` hook replaces a wrapper library.

## D19. Generate frontend API types from the backend OpenAPI schema

- **Status:** Accepted on 21 Oct 2026.
- **Decision:** `npm run api:types` runs openapi-typescript (a development dependency) against `/api/openapi.json` and writes `frontend/src/api/schema.d.ts`. The typed client uses these types.
- **Why:** One source of truth for API shapes. A renamed field becomes a compile error instead of a blank chart in the demo.
- **Alternatives considered:** Hand-written types drift from the backend. A full client generator adds more generated code than we need.
- **Consequences:** Regenerate types whenever an API schema changes. CI checks that the committed types match the current schema.

## D20. Host the demo as one Docker container on Hugging Face Spaces

- **Status:** Accepted on 21 Oct 2026.
- **Decision:** A multi-stage Dockerfile builds the frontend, installs the backend, and runs `urjanetra seed` during the build. The container serves the API and frontend on port 7860 from a Hugging Face Space using the Docker SDK. All visitors share one state, and "Reset demo" restores the seeded story. Render's free tier is the fallback host.
- **Why:** One container gives one public URL with no separate frontend host. Hugging Face Spaces is free, needs no payment card, and offers more memory and CPU than most free web hosts. Seeding during the build means start-up only copies a file.
- **Alternatives considered:** A static-only site would never sleep but could not run the scheduler or Live mode. Cloud credits on AWS or another provider would work if the team has them (`PRD.md` question Q4).
- **Consequences:** Free Spaces sleep after a period without visitors, so the first visit can be slow; the page explains this. Shared state means one visitor's approvals are visible to the next until reset.

## D21. Build the edge path with emulated Modbus meters and MQTT, locally only (P1)

- **Status:** Accepted on 21 Oct 2026.
- **Decision:** For the P1 edge path, emulated Modbus TCP meters (pymodbus) expose simulator values in a PowerLogic-style register map. A Python gateway polls them, keeps a SQLite outbox, runs local alarms and publishes batches with paho-mqtt (QoS 1) to Mosquitto. The backend's MQTT subscriber passes batches to the same ingestion service. This runs in Docker Compose on a laptop, not on the hosted demo.
- **Why:** It shows the protocols the deck names (Modbus and MQTT) and the offline behaviour of stage 3 without any hardware, and it gives the team's IoT work a real, testable deliverable. Keeping it out of the hosted demo avoids running a broker and a real-time simulator on a free host.
- **Alternatives considered:** HTTP batch uploads from the gateway would be simpler but would not show MQTT. A hosted MQTT broker adds an account and another failure point.
- **Consequences:** The register addresses must be checked against the vendor's documentation before we claim compatibility with any specific meter.

## D22. Use one repository with uv, npm and standard linters, type checkers and test runners

- **Status:** Accepted on 21 Oct 2026.
- **Decision:** One Git repository on GitHub with `backend/`, `frontend/`, `deploy/` and `docs/`. Backend: uv for Python and dependencies, ruff for lint and formatting, mypy in strict mode for `src/`, and pytest. Frontend: npm, ESLint with typescript-eslint and react-hooks, Prettier, Vitest with Testing Library and jsdom, and Playwright (P1) for screenshots. GitHub Actions runs every check on each push. Diagrams are written in Mermaid. Commit messages follow Conventional Commits.
- **Why:** These are the most common tools for each language, so new contributors and coding assistants already know them. One repository keeps the API schema, the generated types and the docs in step.
- **Alternatives considered:** Poetry or pip-tools instead of uv are slower and do not manage the Python version. Biome could replace ESLint and Prettier but is less familiar.
- **Consequences:** Libraries without type information (scikit-learn, PuLP) are declared as untyped modules for those packages only in `pyproject.toml`. Our own code is never excluded from type checking (`CLAUDE.md`).

## D23. Store time in UTC and use Asia/Kolkata plant time for shifts and tariffs

- **Status:** Accepted.
- **Decision:** Store every timestamp as UTC Unix seconds, aligned to the minute. Use `Asia/Kolkata` (UTC+05:30, no daylight saving) for shifts, breaks, tariff slots and display. Shift C (22:00–06:00) belongs to the date on which it starts. Simulated day 1 is Monday 5 January 2026.
- **Why:** UTC storage avoids ambiguity. Tariff slots and shifts are defined in local time, so conversion happens in one helper module (`domain/time.py`).
- **Consequences:** Tests cover readings at 23:59, 00:00 and 05:59 to make sure they fall into the correct shift.

## D24. Label the provenance of every number and show a "Simulated data" notice everywhere

- **Status:** Accepted (deck slide 10 already separates Projected, Observed and Validated).
- **Decision:** Every displayed number carries one of four labels: Simulated, Projected, Verified in simulation, or Measured. A "Simulated data" notice is visible on every screen, in the video and in the deck.
- **Why:** Judges, lenders and future pilot plants must never mistake a simulation for a measurement. Honest labelling is also part of UrjaNetra's promise of "proof, not promises".
- **Consequences:** Screenshots always include the notice. The deck's impact table gains a "Simulated" column next to "Projected".

## D25. Use a role switcher instead of a login

- **Status:** Accepted on 21 Oct 2026.
- **Decision:** The dashboard has an Owner, Supervisor and Operator switcher that changes the view and the allowed actions. There are no accounts or passwords.
- **Why:** Judges must be able to try every role without signing up, and building real authentication would use time the team needs for the core loop.
- **Consequences:** The README and the About panel state that the switcher is not security. Production would use phone OTP login with roles for each plant.

## D26. Make reports printable HTML pages instead of using a PDF library

- **Status:** Accepted on 21 Oct 2026.
- **Decision:** The verified-savings and carbon reports (F17) are web pages with print styles. Users save them as PDF from the browser. CSV export comes from the API.
- **Why:** This needs no new dependency. Server-side PDF libraries either need system packages (WeasyPrint) or a lot of layout code (ReportLab).
- **Consequences:** The PDF layout depends on the browser. Signed PDF reports for lenders are a production feature.
