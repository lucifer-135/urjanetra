# PRD: UrjaNetra Phase 2 prototype

| Item | Value |
|---|---|
| Product | UrjaNetra, an AI energy co-pilot for Indian SME factories |
| Event | Schneider Electric Yuva Yodha Energy Tech Hackathon 2026, Challenge 04: Smart Manufacturing |
| Phase | Phase 2, prototype and judging (11 October to 22 November 2026) |
| Team | NOT_SOMEONE_IMPORTANT, IIT (ISM) Dhanbad |
| Document owner | Shivansh Gautam (product lead) |
| Status | Draft for team review, 21 October 2026 |
| Related documents | `ARCHITECTURE.md`, `DECISIONS.md`, `PLAN.md`, `DESIGN.md`, `HANDOFF.md` |

## 1. Summary

UrjaNetra helps small and medium factories use less energy per tonne of output without losing output or quality. In Phase 2 we will build a working software prototype that runs the whole UrjaNetra loop (sense, think, act, verify) on a simulated induction foundry that produces 240 tonnes of liquid metal a month.

The prototype will show that UrjaNetra can:

1. measure energy for each major machine and for each tonne produced,
2. compare that energy with a baseline that adjusts for production, product mix and weather,
3. detect energy waste and early motor faults,
4. plan furnace melting into cheaper Time-of-Day (ToD) tariff hours within production limits,
5. ask a supervisor to approve every process change, with alerts in English and Hindi,
6. verify each saving and count it only when output and rejection rate hold.

All plant data in the prototype is simulated. The prototype states this on every screen, in the demo video and in the deck.

## 2. The problem

Energy-intensive small factories run ageing furnaces, compressors and motors with one utility meter and a monthly bill. They cannot see which machine wasted energy, how scheduling changed their bill, or what to fix first.

| Fact | Source |
|---|---|
| Industry uses 35–40% of India's energy. Energy is 15–30% of production cost in energy-intensive SMEs. | Challenge 04 brief |
| Motor-driven systems use about 70% of industrial electricity. | [Powerline](https://powerline.net.in/2022/08/05/sustainable-cost-cutting/) |
| Auditors in the Kolhapur foundry cluster report that operational and maintenance fixes can save 9–45% of energy. | [Down To Earth](https://www.downtoearth.org.in/renewable-energy/maharashtras-clean-industry-plan-runs-into-funding-and-policy-gaps-in-kolhapur-foundries) |
| The induction furnace norm is 620 kWh per tonne, while sampled Indian foundries use 700–750 kWh per tonne. | [Indian Foundry Congress paper](https://www.foundryinfo-india.org/tech_section/pdf/57ifctp12.pdf) |
| Under ToD tariffs, industrial power costs at least 20% more at peak and at least 20% less in solar hours. A 2026 draft rule proposes ToD for all industrial consumers above 10 kW by 1 April 2027. | [Energetica India](https://www.energetica-india.net/news/mop-releases-draft-electricity-consumer-rights-rules-2026-proposes-demand-response-tod-tariffs) |
| The EU carbon border tax (CBAM) has been in its definitive regime since 1 January 2026, so metal exporters must report verified emissions. | [Green Sutra](https://greensutra.in/?p=236766) |
| BEE's ADEETIE scheme gives 3–5% interest subvention to MSMEs that prove at least 10% verified energy savings. | [BEE ADEETIE](https://beeindia.gov.in/adeetie.php) |

Waste persists for three reasons (deck slide 2): plants have no machine-level visibility, no energy manager to act on data, and no way to prove a saving to lenders and buyers. Plant owners also fear that saving energy will cost output or quality.

## 3. Goals and non-goals

### Goals

- **G1.** Show the complete loop working end to end in a 3–5 minute demo video and on a live demo link.
- **G2.** Produce reproducible results from simulation, where each claim is tied to a named test (section 9).
- **G3.** Show that savings never cost output or quality: hard constraints, human approval and guardrails all work in the prototype.
- **G4.** Keep the design ready for real plants. Everything after data ingestion is the same code that a real edge gateway would feed.
- **G5.** Produce every Phase 2 submission item by Saturday 21 November 2026, one day before the deadline (section 11).

### Non-goals for Phase 2

- We will not build hardware. A small bench meter is an optional stretch goal (F19).
- We will not use real plant data, user accounts or more than one plant.
- The system will never control furnace power, pouring or process settings automatically.
- We will not build production-grade security, billing or device management.
- We will not use a large language model in the decision path (`DECISIONS.md` D15).

## 4. Users

| User | What they need from UrjaNetra | Where they meet it in the prototype |
|---|---|---|
| Owner | To see money saved, whether output and quality held, and proof they can show to lenders and buyers. | Overview and Verified savings, on a phone or laptop |
| Plant supervisor | To know what to fix first, to approve or reject each change, and to plan tomorrow's melting. | Approvals, Melting plan, Energy by machine, Furnace heats, Machine health |
| Furnace and utility operators | Short, clear instructions in their own language, and a simple way to report that the work is done. | Alerts (WhatsApp-style preview) |
| Maintenance team | Early warning of failing motors and pumps, with time to plan a repair. | Machine health and alerts |
| Lenders, buyers and ESCOs (later) | Verified savings and carbon figures they can trust. | Printable reports (F17, P1) |
| Hackathon judges | To understand the loop quickly and see that the numbers are honest. | Demo video, live link and deck |

## 5. Demo story: 16 simulated weeks at Demo Foundry A

The prototype replays 16 weeks at a simulated foundry called **Demo Foundry A**. The timeline follows the onboarding plan on deck slide 5: install in week 0, learn the baseline in weeks 1–4, improve in weeks 5–16, and issue the first verified-savings report at week 16. Simulated day 1 is Monday 5 January 2026, and day 112 is Sunday 26 April 2026.

| Sim day | Week | What happens in the plant | What UrjaNetra does | Deck slide |
|---|---|---|---|---|
| 1 (Monday) | 1 | The kit is installed. The plant runs as usual, with the four everyday losses present. | Records data and starts learning the baseline. It makes no process recommendations yet. | 5 |
| 7 (Sunday) | 1 | The compressor is left running all Sunday. | Sends a basic alarm to the supervisor for information only. Nobody changes the process, so the baseline stays clean. | 5 |
| 29 (Monday) | 5 | The improvement phase starts. | Freezes the baseline model and proposes fixes for losses L1–L5 (section 7.3), each with kWh and ₹ per day. | 4, 9 |
| 29–36 | 5–6 | The supervisor approves the holding-time target, lid discipline, leak repair, compressor auto-off, full heats (after one "Decide later"), motor idle switch-off, pump staggering and the daylight lighting schedule. | Checks hard constraints, sends work instructions to operators and records every step in the event log. | 8 |
| 32 (Thursday) | 5 | The plant follows its first Time-of-Day melting plan. | Proposes the next day's plan at 18:00 each working day. The supervisor approves it. | 9 |
| 38 (Wednesday) | 6 | A compressed-air hose ruptures at 14:20 (event E1). | Detects the new leak within one shift and recommends a repair. The leak is fixed on day 42 (Sunday). | 9 |
| 49 (Sunday) | 7 | The sand plant is left running on a Sunday (event E4). | Alerts the operator within 30 minutes. The operator switches it off and replies "Done". | 9 |
| 55 onwards | 8–10 | The sand mixer motor bearing starts to wear (event E2). | The motor's health score falls. A warning on about day 66 estimates the days left before the alarm level. The bearing is replaced in the planned stop on day 70 (Sunday). | 7, 9 |
| 56 (Sunday) | 8 | An extra fettling shift runs for an urgent order. | Flags an unusual load. The supervisor rejects the alert as planned work and records the reason. | 8 |
| 60 onwards | 9–11 | A cooling pump slowly loses efficiency (event E3): its power rises by 10% over 20 days. | Flags the drift. The pump is repaired in the planned stop on day 77 (Sunday). | 9 |
| 78–85 | 12 | Guardrail test (event E5). UrjaNetra proposes a stricter 12-minute holding target and the supervisor approves it. Rejects on SG iron castings rise. | The guardrail moves to "Drifts". Savings on those days are not counted. UrjaNetra proposes a revert, which is approved on day 83, and rejects return to normal. | 8 |
| 112 (Sunday) | 16 | The simulation ends. | Produces the first verified-savings report for weeks 5–16. | 5, 10 |

Event E5 is a designed test of the guardrail. It shows what happens when a recommendation goes too far for one product, which is the promise on deck slide 8.

## 6. Features and acceptance criteria

Priorities: **P0** must ship for the demo. **P1** ships if P0 is complete for that owner. **P2** is a stretch goal.

### P0

**F1. Simulated foundry.** A deterministic simulator produces plant data for Demo Foundry A.
- The seed command with the `demo` scenario and seed 42 produces 112 days of data: 1-minute power for 7 metered channels and the derived lighting and misc channel, 10-minute vibration and temperature for 3 motors, a heat log and a shift production log.
- With no actions in effect, any 4-week period reproduces the deck baseline: furnace 720 ± 15 kWh/t, plant 928 ± 25 kWh/t, each auxiliary group within ±5% of its monthly figure, and output 240 ± 5 t.
- With actions A1–A9 in effect for a full 4-week period, the furnace reaches 655 ± 15 kWh/t and the plant 830 ± 25 kWh/t.
- The same seed, scenario and decisions always produce identical data. Random draws that do not depend on decisions (production plan, weather, meter noise) are identical between the story run and the counterfactual run.
- The answer key (true losses, events and action effects) is stored separately, and no model reads it.

**F2. Data pipeline and simulation clock.**
- Ingestion is idempotent: sending the same batch twice stores each reading once.
- 15-minute rollups and shift totals equal the sum of the 1-minute data (difference below 0.1%).
- Story mode: moving the clock to any day shows the data and decisions as they were at that time, within 1 second.
- Live mode: stepping forward by 1 hour or 1 day simulates from the current time using the decisions made so far. A 1-day step finishes within 10 seconds on the hosted demo.
- Reset restores the seeded story.

**F3. Energy and production KPIs.**
- For each shift, day and week: plant SEC, furnace SEC, energy per good tonne, kWh by load group, ₹ by tariff slot, kg CO₂, output, rejection rate and the share of furnace energy used in peak hours.
- A shift or day with no production shows "No production" instead of an SEC value.

**F4. Baseline and SEC model.**
- One regression model for each load group, trained at shift level on weeks 1–4, with the features listed in `ARCHITECTURE.md` section 6.6.
- The Verified savings screen explains model quality (R², CV(RMSE), NMBE) in plain words.
- Meets target R1.

**F5. Waste detection.**
- Nine engineering rules (W-AIR-BREAK, W-AIR-LEAK, W-HOLD, W-LID, W-PART, W-PEAK, W-IDLE, W-PUMP, W-LIGHT) and an Isolation Forest anomaly detector for each channel.
- Each event records its start time, detection time, channel, estimated kWh and ₹ per day, confidence (High or Medium) and the evidence behind it.
- Meets target R2.

**F6. Machine health.**
- For each of the 3 motors: a daily health score from 0 to 100, based on vibration, temperature and motor power compared with the motor's own first 4 weeks; a state (Learning, Healthy, Watch, Warning or Alarm); and the estimated days until the alarm level.
- Meets target R3.

**F7. Recommendations, constraint check and approvals.**
- Each detected loss maps to an action from the catalogue (A1–A11, section 7.4) with expected kWh, ₹ and kg CO₂ per day, and the expected effect on output and quality.
- Every recommendation passes the constraint check before anyone sees it. A blocked recommendation is logged with its reason and is not sent.
- Approval levels are Inform, Approve (the default) and Auto, pre-approved (non-critical loads only). An action that touches furnace power, pouring or process settings can never be Auto. This rule is enforced in code and tested.
- The supervisor can Approve, Reject (a reason is required) or Decide later. The operator marks the work Done. Every step is an event with time, role and name, and the history is visible.
- Submitting the same decision twice creates only one event.

**F8. Alerts.**
- Plain-language templates in English and Hindi for every alert type, with numbers in Indian format.
- The Alerts screen shows a WhatsApp-style preview for each role, with reply buttons (1, 2, 3) that call the same decision API as the dashboard.
- Alerts for machines left running are created within 30 simulated minutes.

**F9. Time-of-Day melting plan.**
- For each working day, the scheduler proposes heat start times and furnaces that minimise energy cost within these limits: daily tonnage, one heat per furnace at a time, the demand limit, mould store capacity and crew limits per shift.
- The Melting plan screen compares the usual pattern with the proposed plan (₹, peak share and solar share) and lists each limit with its remaining margin.
- If no plan meets every limit, the screen says which limit makes it impossible.
- Meets target R4.

**F10. Verification of savings (M&V) and guardrails.**
- Daily avoided energy equals the adjusted baseline minus actual energy, for each load group and for the plant.
- ₹ savings are split into energy savings and Time-of-Day savings. CO₂ avoided is shown.
- Each day has a guardrail state: Checking (fewer than 3 working days since the last change), Holds or Drifts. Savings count only on Holds days. Checking days are counted once the check that ends them returns Holds.
- On Drifts, the system lists the changes made in the previous 7 days and proposes reverting the most recent process change.
- Meets targets R5 and R6.

**F11. Web dashboard.**
- Screens: Overview, Energy by machine, Furnace heats, Approvals, Melting plan, Machine health, Verified savings and Alerts (`DESIGN.md`).
- A role switcher for Owner, Supervisor and Operator. It changes the view and the allowed actions; it is not a login.
- A "Simulated data" notice is visible on every screen and therefore in every screenshot.
- Overview and Alerts work at 390 px width. The other screens are designed for 1280 px and remain usable at 768 px.

**F12. Demo controls.**
- A dock with Story and Live modes, play and pause, step buttons, chapter markers for the days in section 5, and reset.

**F13. Evaluation report.**
- One command writes `docs/results/results.md` and `docs/results/results.json` with targets R1–R7, the method and the seed. Running it twice gives identical numbers.

**F14. Hosted demo.**
- A public link opens the seeded story at day 66, where savings are visible and one decision is waiting.
- When the server is awake, the first screen loads in under 10 seconds. If the server is waking from sleep, the page says that it can take up to a minute.

### P1

**F15. Edge data path.** Emulated Modbus TCP meters for 3 channels feed an edge gateway with a local outbox and local alarms, which publishes over MQTT to the ingestion service. It runs locally with Docker Compose. Demo: the network is disconnected for 10 minutes, no data is lost, and the local alarm still fires.

**F16. Real WhatsApp messages.** Selected alerts are sent through the Twilio WhatsApp Sandbox to registered team phones. Replies (1, 2, 3) arrive through a webhook with signature checking and become decisions. The in-app preview stays the default.

**F17. Reports.** Printable monthly verified-savings and carbon report pages (saved as PDF from the browser) and CSV export.

**F18. Carbon ledger.** Scope 2 emissions from electricity using the CEA factor, optional Scope 1 inputs (diesel generator litres), a kg CO₂ per tonne trend, and a hash-chained event log that shows if a record was changed.

### P2

- **F19.** Bench meter: an ESP32 board with a PZEM-004T meter on a small real load, publishing to the same MQTT topic.
- **F20.** Check the machine-health method on a public run-to-failure bearing dataset (for example the NASA IMS bearing data).
- **F21.** Anonymous peer benchmarking across 5 simulated plants in one cluster.
- **F22.** Marathi alert templates.
- **F23.** Dark theme.
- **F24.** Retrofit list (for example IE3 motors and variable-speed drives) with payback estimates.

## 7. Model plant and data

### 7.1 Data provenance

All prototype data is **simulated** by our own plant simulator. The simulator is calibrated to published figures and to the team's model from the idea phase (`HANDOFF.md` section 5). No real plant data is used. If F19 ships, one bench channel will be real measured data and will be labelled "Measured".

### 7.2 Demo Foundry A

In the simulation, one "month" means one 4-week period with 24 working days (Monday to Saturday). This matches the deck's 240 t/month model.

| Parameter | Value | Source or reason |
|---|---|---|
| Plant type | Induction foundry making grey iron and SG iron castings | Beachhead segment (`HANDOFF.md` section 2) |
| Output | 10 t of liquid metal per working day on average, 240 t per 4-week month | Deck slides 9–10 |
| Product mix | 60% grey iron and 40% SG iron by weight, varying daily | Team assumption |
| Furnaces | 2 medium-frequency induction furnaces, 1.0 t crucible, 650 kW each | Team assumption |
| Demand limit | 1,250 kVA contract demand at power factor 0.95 (1,187 kW) | Team assumption; both furnaces cannot melt at full power together |
| Shifts | A 06:00–14:00, B 14:00–22:00, C 22:00–06:00, with a 30-minute break in each shift at 10:00, 18:00 and 02:00 | Team assumption |
| Moulding | Runs in all 3 shifts at a constant rate. The mould store holds up to 3 t of moulds waiting for metal. | Team assumption; limits how far melting can move |
| Crew limits | Up to 5 heats in shift A, 5 in shift B and 3 in shift C | Team assumption |
| Baseline energy per month | Furnaces 172,800 kWh (720 kWh/t); compressed air 14,000; sand plant and fettling 22,000; cooling pumps 9,000; lighting and misc 5,000; total 222,800 kWh (928 kWh/t) | Deck slide 10 |
| Tariff | Normal ₹7.50/kWh; peak ₹9.00/kWh (06:00–09:00 and 18:00–22:00); solar ₹6.00/kWh (09:00–17:00) | Deck multipliers; the hours are a model assumption (question Q2) |
| Emission factor | 0.727 t CO₂ per MWh | CEA 2023-24 database |
| Casting yield | 65% of liquid metal becomes castings; runners and risers are re-melted | Team assumption |
| Rejection rate | 4.0% of casting weight on average, with a daily standard deviation of 0.5 percentage points | Team assumption |

### 7.3 Everyday losses in the baseline (L1–L5)

These losses are present from day 1. They map to the rows of deck slide 9.

| Loss | Baseline behaviour in the simulator | Actions | Effect assumed in the deck |
|---|---|---|---|
| L1 Compressed air | Leaks equal to 30% of loaded demand. The compressor is left running in breaks and on half of the Sundays. | A1, A2 | −25% compressor energy (−3,500 kWh/month) |
| L2 Furnace practice | Average holding time is 30 minutes (best quartile 18 minutes). The lid is open for half of the holding time. Average charge is 0.92 t in a 1.0 t crucible. | A3, A4, A5 | Furnace 720 to 655 kWh/t (−15,600 kWh/month) |
| L3 Peak-hour melting | Heats are spread through the day by habit, so about 30% of furnace energy falls in peak hours. | A6 | About ₹94,000 per month in the deck model, with the same kWh |
| L4 Motors and pumps | Sand plant and fettling motors run idle between batches and in breaks. Cooling pumps run at full flow all day. | A7, A8, A10 | −12% motor energy (−2,640) and −15% pump energy (−1,350 kWh/month) |
| L5 Lighting and misc | Shed lights stay on in daylight hours. | A9 | −10% (−500 kWh/month) |

**Important:** the size of each saving is an input to the simulator, taken from the deck's assumptions. The simulation therefore cannot prove how much a real plant will save. It tests whether UrjaNetra finds each loss, plans within limits, keeps people in control and measures savings correctly. Section 9 reports these abilities separately from the headline SEC result.

### 7.4 Action catalogue (A1–A11)

| Code | Action | Default approval level | Touches |
|---|---|---|---|
| A1 | Repair compressed-air leaks | Approve | Maintenance |
| A2 | Switch off the compressor in breaks and on non-working days | Auto, pre-approved | Non-critical load |
| A3 | Set a furnace holding-time target (15 minutes; the E5 test uses 12) | Approve | Furnace practice |
| A4 | Keep the furnace lid closed during holding | Approve | Furnace practice |
| A5 | Charge full heats with clean, dry, sized scrap | Approve | Furnace practice |
| A6 | Follow tomorrow's Time-of-Day melting plan | Approve | Schedule |
| A7 | Switch off sand plant and fettling motors after 10 idle minutes | Approve | Non-critical load |
| A8 | Run cooling pumps according to furnace state | Approve | Utility with a safety interlock |
| A9 | Switch off shed lighting in daylight hours | Auto, pre-approved | Non-critical load |
| A10 | Repair a motor or pump in the next planned stop | Approve | Maintenance |
| A11 | Revert a recent change | Approve | Whatever the original change touched |

### 7.5 Scripted events (E1–E5)

| Event | Day | What happens | Expected detection |
|---|---|---|---|
| E1 | 38, 14:20 | A compressed-air hose ruptures: +8 kW continuous load. | W-AIR-LEAK and the anomaly detector, within one shift |
| E2 | 55 onwards | The sand mixer motor bearing wears. Without repair, vibration would reach the alarm level around day 80. | Machine health warning at least 7 days before the alarm level |
| E3 | 60 onwards | The cooling pump loses efficiency: power rises by 10% over 20 days. | Machine health or the anomaly detector, within 14 days |
| E4 | 49, 06:00 | The sand plant is left running on a Sunday. | W-IDLE, within 30 minutes |
| E5 | 78–85 | The 12-minute holding target raises rejects on SG iron castings from 4% to 8%. | Guardrail Drifts within 5 working days |

The planned extra fettling shift on day 56 is not a loss. It tests that a supervisor can reject an alert with a reason. It counts as a false alert in target R2.

## 8. Definitions

| Term | Meaning in this prototype |
|---|---|
| Plant SEC | Total plant kWh ÷ tonnes of liquid metal tapped. This is the headline metric (`DECISIONS.md` D03). |
| Furnace SEC | Furnace kWh ÷ tonnes of liquid metal tapped. It is comparable with the 620 kWh/t norm. |
| Energy per good tonne | Total plant kWh ÷ tonnes of castings that passed inspection. |
| Baseline | Energy each load group would use without our changes, predicted by a regression model trained on weeks 1–4 at the same output, product mix and weather. |
| Adjusted baseline | The baseline model's prediction for the actual conditions of a reporting day. |
| Avoided energy | Adjusted baseline minus actual energy. |
| Energy performance index | Actual kWh ÷ expected kWh for a shift. Below 1.0 is better than baseline. |
| Guardrails | Output must stay at or above 98% of plan, and the rejection rate must stay within 1.0 percentage point of the baseline average, both over the last 5 working days. |
| Provenance labels | Simulated (from the simulator), Projected (from the deck's planning model), Verified in simulation (passed M&V and guardrails), Measured (real meter data; none in P0). |
| Approval levels | Inform (dashboard only), Approve (the supervisor approves each change), Auto, pre-approved (non-critical loads only, with operator override). |
| Never automated | Furnace power, pouring and process settings. |

## 9. Success metrics and how we measure them

Targets R1–R6 test what UrjaNetra can do. Target R7 is the headline result. All are measured by `urjanetra eval` on the seeded story (F13).

| ID | Ability tested | Target | How it is measured |
|---|---|---|---|
| R1 | Baseline model accuracy | Daily plant energy on held-out days 22–28: CV(RMSE) ≤ 10% and NMBE within ±2% | Train on days 1–21 and test on days 22–28 |
| R2 | Waste and fault detection | Each loss L1–L5 is recommended within the first 3 working days of week 5, with estimated waste within ±25% of the true value. E4 is detected within 30 minutes, E1 within one shift and E3 within 14 days of onset. No more than 1 false alert per week on average in weeks 5–16. | Detected events compared with the answer key |
| R3 | Early warning of motor faults | The E2 warning comes at least 7 days before the counterfactual run reaches the alarm level. Healthy motors never fall below Watch. | Answer key and counterfactual run |
| R4 | Melting plans | Every plan meets every hard limit when replayed in the simulator. Furnace energy in peak hours is at most 12% on planned days. Each plan solves within 20 seconds. | Simulator replay and solver logs |
| R5 | Accuracy of verified savings | Verified avoided energy for weeks 5–16, on counted days, is within ±5% of the true avoided energy from the counterfactual run. | M&V output compared with the counterfactual |
| R6 | Guardrail | E5 is marked Drifts within 5 working days of rejects rising. No savings are counted on Drifts days. The state returns to Holds after the revert. | Event log and daily M&V records |
| R7 | Headline result (calibration check) | Plant SEC in weeks 13–16 is at least 10% below the adjusted baseline, with output at least 98% of plan and rejection rate within 0.5 percentage points of baseline outside the E5 window. | M&V summary. This follows from the assumed savings, so we report it as a simulation result, not as proof of real-plant savings. |

**Key success metric for the submission:** plant SEC in kWh per tonne of liquid metal, verified against the adjusted baseline with output and rejection rate held.

## 10. Non-functional requirements

| ID | Requirement |
|---|---|
| N1 Reproducibility | The same seed, scenario and lockfiles produce identical results on any machine. Results come from scripts and are never typed in by hand. |
| N2 Honesty | Every displayed number has a provenance label. The "Simulated data" notice is always visible. The deck and video say that the data is simulated. |
| N3 Performance | Pages load in under 2 seconds on the warm hosted demo. API responses for default ranges take under 500 ms. Story-mode seek takes under 1 second. |
| N4 Availability | The hosted demo stays available from 16 November until judging ends. A restart restores the seeded story. |
| N5 Accessibility | WCAG 2.2 AA contrast, full keyboard use and visible focus. Status is never shown by colour alone. |
| N6 Language | Hindi is used only in alert messages, which are available in English and Hindi. The dashboard, reports, API messages, deck, video narration and all other text are in English only. A native speaker on the team reviews every Hindi template. |
| N7 Safety | The never-automated list is enforced in code and covered by tests. |
| N8 Security (prototype level) | No secrets in the repository. The ingest endpoint needs a token. Twilio webhooks are signature-checked. The role switcher is documented as not being authentication. |
| N9 Code quality | CI runs lint, type checks and tests on every push, and they must pass on `main` (`CLAUDE.md`). |

## 11. Phase 2 submission checklist

| Form field | What we will submit | Produced by | Suggested owner | Due |
|---|---|---|---|---|
| Project name | UrjaNetra | Done | Shivansh | Done |
| Prototype stage | Working software prototype, tested in simulation; no plant pilot yet | This PRD | Shivansh | 20 Nov |
| What the prototype does and key features | Short description of the P0 features that shipped (F1–F14) | Section 6 and results report | Shivansh | 20 Nov |
| Architecture or flow diagram (image or PDF) | PNG and PDF exports of the `ARCHITECTURE.md` diagrams | `PLAN.md` Task 32 | Aman | 18 Nov |
| Technologies used | Tech stack from `ARCHITECTURE.md` section 5 | Architecture | Aman | 20 Nov |
| Third-party integrations or APIs | Twilio WhatsApp Sandbox (if F16 ships), Hugging Face Spaces hosting, GitHub | Architecture | Aman | 20 Nov |
| Data used | Simulated plant data calibrated to published figures (section 7), with sources; no real plant data | Section 7 | Divy | 20 Nov |
| Demo video, 3–5 minutes | Unlisted YouTube link following the section 5 story | `PLAN.md` Task 32 | Rishabh | 19 Nov |
| Live demo link | Hugging Face Space URL | `PLAN.md` Task 30 | Aman | 16 Nov |
| Source code repository | GitHub repository `lucifer-135/urjanetra` (private until it is made public before submission) | `PLAN.md` Tasks 1 and 32 | Aman | 22 Oct |
| Presentation deck (PDF, at most 15 slides) | Updated deck with prototype slides and simulated results | `PLAN.md` Task 32 | Shivansh | 20 Nov |
| Screenshots (zip) | 12 desktop and 2 mobile screenshots listed in `DESIGN.md` section 12 | `PLAN.md` Task 32 | Rishabh | 18 Nov |
| The problem today, with numbers | Section 2 facts | This PRD | Shivansh | 20 Nov |
| Results achieved or expected, and how measured | R1–R7 from the results report; method: simulation | F13 | Divy | 18 Nov |
| Key success metric and improvement | Plant SEC with guardrails held (R7), labelled as a simulation result | F13 | Divy and Shivansh | 18 Nov |
| Cost to build and cost to scale | Section 12 | This PRD | Shivansh | 20 Nov |
| Business model | Pricing and payback from `HANDOFF.md` section 5 | Handoff | Shivansh | 20 Nov |
| Next steps and rollout | Pilot plan from deck slide 11 | Deck | Shivansh | 20 Nov |
| Broader impact | Scale figures (0.6 TWh, 0.44 Mt CO₂ and ₹450 crore a year) and social benefits | Handoff | Shivansh | 20 Nov |

Deck changes needed for Phase 2: fix the SEC definition on slides 4 and 12 (question Q1), add a "Simulated" column to the impact table on slide 10, and add up to 3 slides on the prototype (what we built, results, demo links). The deck must stay at 15 slides or fewer.

## 12. Prototype cost and cost to scale (first estimate)

These are estimates. The team must confirm them before submission.

**Cost to build the prototype**

| Item | Cash cost |
|---|---|
| Software libraries and tools (open source) | ₹0 |
| Hosting on Hugging Face Spaces (free CPU tier) and GitHub | ₹0 |
| Twilio WhatsApp Sandbox (F16) | ₹0 within the trial credit |
| Optional bench meter (F19): ESP32 board, PZEM-004T meter with current transformer, enclosure | About ₹2,500 |
| Optional domain name | About ₹1,000 per year |
| **Total cash** | **₹0 to about ₹3,500** |

Team time is about 250 person-hours over 5 weeks (4 people at about 12 hours a week). Existing personal tool subscriptions are not counted.

**Estimated cost to scale (per plant, Pro offer)**

| Item | Estimate |
|---|---|
| Hardware kit including installation | ₹1.54 lakh (deck figure; vendor quotes pending) |
| Cloud hosting and storage | About ₹200–500 per month at 300 plants |
| 4G data connection for the gateway | About ₹150–300 per month |
| WhatsApp utility messages | Under ₹100 per month at 10 alerts a day (check current Meta pricing) |

The proposed monthly fee of ₹12,000 covers these running costs. Field installation and customer support costs still need an estimate.

## 13. Risks and mitigations

| Risk | Mitigation |
|---|---|
| The scope is too large for 4 weeks. | Strict P0, P1 and P2 priorities. P1 work starts only when the owner's P0 work is done. Weekly scope review every Monday. |
| Diwali (Sunday 8 November) and coursework reduce team capacity. | The critical path (simulator, models, workflow) is planned to finish before Diwali week. 21–22 November are buffer days. |
| Results look circular because savings are simulator inputs. | Report abilities (R1–R6) separately from the headline (R7), and state the assumptions clearly in the deck and the video. |
| The hosted demo sleeps and wakes slowly. | The demo video is the primary evidence. The page explains a slow first load. The team checks the link daily from 16 November. |
| The scheduler is slow or finds no plan. | Solver time limit, a fallback to the usual pattern with an explanation, and tests for infeasible cases. |
| Twilio sandbox limits (each phone must opt in, sessions expire). | The in-app preview stays the default. The real-phone segment of the video is recorded once. |
| Simulated data is mistaken for real data. | Persistent notice, provenance labels, and clear statements in the deck and video. |
| Hindi templates contain errors. | Every template is written and reviewed by a native speaker on the team. Messages are never machine-translated at runtime. |
| Team members are new to parts of the stack. | A conventional stack, `CLAUDE.md` rules, small tasks with tests, and pairing on the scheduler and M&V tasks. |

## 14. Open questions for the team

| ID | Question | Proposed answer |
|---|---|---|
| Q1 | Which SEC denominator do we use? Deck slide 4 says "tonnes of good output", but slides 9–10 compute 928 and 830 kWh per tonne of liquid metal. | Use liquid metal for the headline and show energy per good tonne as a second metric. Update slides 4 and 12 (`DECISIONS.md` D03). |
| Q2 | Which state's Time-of-Day hours should the model use? | Keep the model hours in section 7.2 for Phase 2. Switch to the pilot state's DISCOM schedule once the pilot cluster is chosen. |
| Q3 | Are the guardrail limits right (output at least 98% of plan; rejects within 1.0 percentage point; 3 working days of checking)? | Accept them for the prototype and review them with a foundry expert before the pilot. |
| Q4 | Can we host on Hugging Face Spaces, or does the team have cloud credits elsewhere? | Use Hugging Face Spaces (`DECISIONS.md` D20). |
| Q5 | Do we show real WhatsApp messages in the video (F16)? | Yes, if F16 is ready by 17 November. Otherwise use the in-app preview only. |
| Q6 | Which languages do the alerts use? | English and Hindi for Phase 2. Add Marathi for a Kolhapur pilot. |
| Q7 | Who owns which tasks? | See the suggested owners in `PLAN.md`. |
| Q8 | Is the repository public, and do `HANDOFF.md` and the deck go into it? | Decided on 21 Oct 2026: the repository `lucifer-135/urjanetra` starts private and is made public before submission. `HANDOFF.md` and the deck stay out of it. |
| Q9 | What is the exact submission deadline and time on the portal? | Check the portal. We plan to submit on 21 November. |
