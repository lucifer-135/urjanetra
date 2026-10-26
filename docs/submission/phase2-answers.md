# Phase 2 form answers (draft for team review)

Each answer follows the sources in `PRD.md` section 11. Every result below is a simulation result from [`docs/results/results.md`](../results/results.md) (scenario demo, seed 42), and no figure comes from a real plant. Every team member should review this draft before it goes into the form.

## Project name

UrjaNetra

## Prototype stage

UrjaNetra is a working software prototype that we tested in simulation. It has not yet been used at a real plant.

## What the prototype does and key features

UrjaNetra runs the full energy-improvement loop (sense, think, act and verify) on a simulated induction foundry that makes 240 tonnes of liquid metal a month. The prototype includes these features:

- **Plant simulator:** A deterministic simulator produces one-minute power readings for each major machine, motor vibration and temperature, furnace heats and shift production for 16 weeks.
- **Energy per tonne and baseline:** The system calculates energy per tonne of liquid metal for the plant and the furnaces, and compares it with a baseline model that adjusts for production, product mix and weather.
- **Waste and fault detection:** Engineering rules and an anomaly detector find idle running, compressed-air leaks and furnace holding losses. A machine-health score warns before a motor reaches its vibration alarm level.
- **Time-of-Day melting plans:** An optimiser plans the next day's furnace heats into cheaper tariff hours while it keeps within crew, mould-store and demand limits.
- **Supervisor approval:** Every process change is checked against four hard limits and then waits for the supervisor, who can approve it, reject it with a reason, or decide later. Operators receive work instructions, and every step is recorded in an event log.
- **Alerts in English and Hindi:** Alerts appear in a WhatsApp-style preview with numbered replies. The same alerts can also be sent to the team's test phones through Meta's WhatsApp Cloud API.
- **Verified savings with quality guardrails:** A saving is counted only when output and the rejection rate hold. If quality drifts, the savings for those days are not counted and UrjaNetra proposes a revert.
- **Dashboard and demo controls:** The web dashboard has eight screens, three roles and a demo dock that jumps between the story's chapters or runs the plant forward in Live mode.
- **Edge path:** Emulated Modbus meters feed an edge gateway that keeps an outbox and local alarms, and publishes over MQTT. In our test, no data was lost while the gateway's network link was cut.

## Architecture or flow diagram

Upload `docs/diagrams/architecture.png` (or `.pdf`) and `docs/diagrams/loop.png` (or `.pdf`).

## Technologies used

The backend uses Python 3.12 with FastAPI, SQLAlchemy and SQLite, pandas, NumPy and scikit-learn (linear regression and Isolation Forest), and PuLP with the CBC solver for the melting plans. The frontend uses React 19, TypeScript, Vite, TanStack Query, Tailwind CSS, Radix UI and Apache ECharts. The edge path uses pymodbus, paho-mqtt and Eclipse Mosquitto in Docker Compose. Tests run with pytest and Vitest, and GitHub Actions checks every change. The demo runs in one Docker container on Render.

## Third-party integrations or APIs

The prototype uses Meta's WhatsApp Cloud API for optional real WhatsApp alerts, Render for hosting the live demo, and GitHub for the code and continuous integration.

## Data used

All data is simulated by our own plant simulator. The simulator is calibrated to published figures: an induction-furnace norm of 620 kWh per tonne against 700–750 kWh per tonne in sampled Indian foundries (Indian Foundry Congress), Time-of-Day tariff multipliers from the 2026 draft consumer rules, and the Central Electricity Authority's grid emission factor of 0.727 tonnes of CO₂ per MWh. The plant itself (240 tonnes a month, two 650 kW furnaces, auxiliary loads and shifts) is our team's model. No real plant data is used, and every screen of the prototype says so.

## Demo video

To be added: the unlisted YouTube link, after recording from `docs/submission/video-script.md`.

## Live demo link

https://urjanetra.onrender.com (The server sleeps when nobody is using it, so the first visit can take about a minute.)

## Source code repository

https://github.com/lucifer-135/urjanetra (The repository will be made public before submission.)

## Presentation deck

To be added: the updated deck as a PDF of at most 15 slides.

## Screenshots

To be added: `UrjaNetra_screenshots.zip`, with the 14 states listed in `DESIGN.md` section 12.

## The problem today, with numbers

Industry uses 35–40% of India's energy, and energy makes up 15–30% of production cost in energy-intensive small and medium factories (Challenge 04 brief). Motor-driven systems use about 70% of industrial electricity (Powerline). Auditors in the Kolhapur foundry cluster report that operational and maintenance changes can save 9–45% of energy (Down To Earth), and sampled Indian foundries use 700–750 kWh per tonne against a norm of 620 (Indian Foundry Congress). Most of these plants have one utility meter and a monthly bill, so they cannot see which machine wasted energy, how scheduling changed the bill, or what to fix first. Owners also worry that saving energy will cost output or quality.

## Results achieved or expected, and how they were measured

We measured seven targets with one command (`urjanetra eval`) on the 16-week simulated story, comparing it with a counterfactual run of the same plant without any changes. All seven targets are met in simulation:

- The baseline model's error on held-out days was 2.42% CV(RMSE), against a target of at most 10%.
- The system recommended all five everyday losses in the first days of week 5, with estimates within ±5% of the true values, and raised 0.17 false alerts per week.
- The motor-health score warned 16 days before the worn bearing would have reached its alarm level.
- On the planned days, 4.28% of furnace energy fell in peak hours, against a target of at most 12%, and every plan kept every hard limit.
- The verified saving was within 0.11% of the true saving in the simulator's answer key.
- The quality guardrail marked the designed quality problem as Drifts within 3 working days, and no savings were counted on those days.
- In weeks 13–16, plant energy per tonne was 11.24% below the adjusted baseline, with output at 100% of plan and the rejection rate at 3.97% against a baseline of 3.90%.

## Key success metric and improvement

Our key metric is plant energy per tonne of liquid metal, compared with an adjusted baseline, with output and quality held. In the simulation's last four weeks it was 11.24% below the adjusted baseline, while output stayed on plan and the rejection rate held. This is a simulation result that follows from our calibration; a pilot plant will measure the real value.

## Cost to build and cost to scale

The prototype costs ₹0 to ₹3,500 in cash: the software is open source, hosting on Render and GitHub is free, WhatsApp test messages are within Meta's free monthly allowance, and an optional bench meter would cost about ₹2,500. The team spent about 250 person-hours. To scale, the Pro hardware kit is estimated at ₹1.54 lakh per plant including installation (vendor quotes are pending), with running costs of about ₹350–900 per plant per month for cloud hosting, a 4G connection and WhatsApp messages. The proposed monthly fee of ₹12,000 covers these running costs.

## Business model

We plan three offers. The Starter offer for micro units is a ₹50,000 kit with a ₹3,000 monthly fee and may pay back in about 7.6 months. The Pro offer for foundries is a ₹1.54 lakh kit with a ₹12,000 monthly fee and may pay back in about 2 months, even if only half of the projected energy saving is realised. A zero-capital offer lets an energy service company fund the kit in return for a share of the verified savings over three years. Verified savings can also help plants qualify for the Bureau of Energy Efficiency's ADEETIE interest subvention, which requires at least 10% verified energy savings. These payback figures are projections from our model plant.

## Next steps and rollout

From January to June 2027, we plan a pilot with five foundries in one cluster: a four-week baseline followed by twelve weeks of live use, with measurement and verification. The pilot's goal is at least 10% lower energy per tonne with output and rejects held. From July 2027 to 2028, we plan to reach about 300 plants in three clusters with energy service companies and ADEETIE finance, and by 2029–2030 we plan to extend to textiles, ceramics and food processing through machine builders.

## Broader impact

If 10,000 small and medium factories each saved 10% of about 600 MWh a year, they would save about 0.6 TWh and 0.44 million tonnes of CO₂ a year, worth about ₹450 crore a year (projection). Owners and workers may benefit from lower costs and fewer breakdowns, electricity distribution companies from lower peak demand, and buyers from credible carbon data, which metal exporters need under the EU's carbon border adjustment mechanism.
