# Phase 2 form answers

One section for each field of the Phase 2 form, in the form's order. The text under each heading is plain text, ready to paste. Every result is a simulation result from [`docs/results/results.md`](../results/results.md) (scenario demo, seed 42). No figure comes from a real plant. Fields marked "To do" still need a file or a link before submitting.

## Project name

UrjaNetra

## Prototype stage

Choose the option closest to "working prototype, tested in simulation". UrjaNetra is complete working software that runs end to end on a simulated plant. It has not yet been used at a real plant.

## What the prototype does, with the key features built

UrjaNetra is an energy co-pilot for small Indian factories. It runs a sense, think, act and verify loop on a simulated induction foundry that makes about 240 tonnes of liquid metal a month with two 650 kW furnaces, over a 16-week story.

- Plant simulator: one-minute power readings for each major machine, motor vibration, furnace heats and shift production for 112 days, with five everyday losses and six events built in.
- Energy per tonne and baseline: energy per tonne of liquid metal for the plant and the furnaces, compared with a baseline model that adjusts for tonnes melted, alloy mix, working hours, moulding and weather.
- Waste and fault detection: rules and an anomaly detector find machines left running, compressed-air leaks and long furnace holding. A motor-health score warns before a bearing reaches its vibration alarm level.
- Time-of-Day melting plans: a solver plans the next day's heats into cheaper tariff hours within the crew, mould-store and demand limits. The plan can be compared under Odisha's and Jammu and Kashmir's tariff hours, and it keeps under a utility's demand-response limit when one is requested.
- Power factor and maximum demand: UrjaNetra watches the power factor and the 15-minute demand in kVA, and warns before a block passes the demand target. In the story it catches a failed capacitor (APFC) panel on day 88.
- Furnace practice: each heat's scrap grade and its heating above the tapping temperature are recorded, so extra melting energy has a cause.
- Supervisor approval: each change is checked against hard limits (metal chemistry, delivery dates, the demand limit, safety) and then waits for the supervisor, who can approve, reject with a reason, or decide later. The screen lists what an approval sets off, step by step. Every step goes into an event log.
- WhatsApp alerts in English and Hindi: the supervisor approves by replying 1, 2 or 3, and the operator gets work instructions in Hindi. Alerts show in an in-app preview and can also reach real phones through the WhatsApp Cloud API.
- Verified savings with quality guardrails: a saving counts only on days when output is at least 98% of plan and rejects stay within 1 percentage point of normal. If quality drifts, those days are not counted and UrjaNetra proposes a revert.
- Reports and upgrades: a printable month of verified savings, a carbon report with kg of CO2 per tonne of good castings for each product, an energy-efficiency loan pack for the ADEETIE scheme, and a first look at equipment upgrades and rooftop solar with a battery.
- Dashboard for three roles: the owner, supervisor and operator each see their own screens first. Technical words open a plain explanation with a tap, and the operator has a list of open tasks. It works on a phone.
- Edge path: emulated Modbus meters feed an edge gateway with an outbox and local alarms, which publishes over MQTT. In our test no data was lost while the gateway's network link was cut.

## Solution architecture or flow diagram

To do: upload `docs/diagrams/architecture.pdf`. The form takes one file. If it accepts a second, add `docs/diagrams/loop.pdf`, the sense, think, act and verify loop.

## Technologies used: languages, frameworks, tools, hardware, AI/ML, cloud

Languages: Python 3.12 and TypeScript.
Backend: FastAPI, Pydantic, SQLAlchemy and SQLite.
AI/ML and optimisation: scikit-learn (linear regression baselines and Isolation Forest anomaly detection), pandas and NumPy, and PuLP with the CBC solver for the melting plans.
Frontend: React 19, Vite, TanStack Query, Tailwind CSS, Radix UI and Apache ECharts.
Edge: pymodbus for the meters, paho-mqtt with Eclipse Mosquitto, and Docker Compose.
Hardware: none for the prototype. The meters are emulated with Modbus TCP, the protocol of common industrial energy meters.
Testing and delivery: pytest, Vitest, ESLint, Ruff and mypy, run by GitHub Actions on every change.
Cloud: one Docker container on Render's free web service.

## Third-party integrations or APIs used, if any

Meta's WhatsApp Cloud API, used directly or through Kapso, for optional real WhatsApp alerts and replies. Render hosts the live demo, and GitHub holds the code and runs the checks. No paid AI API is used: all models run inside the app.

## Data used: source, and whether it's real, sample or simulated

All data is simulated by our own plant simulator, and every screen says so. The simulator is set to published figures: an induction-furnace norm of 620 kWh per tonne against 700 to 750 kWh per tonne in sampled Indian foundries (Indian Foundry Congress), Time-of-Day tariff ratios from the 2026 draft consumer rules, and the Central Electricity Authority's grid emission factor of 0.727 tonnes of CO2 per MWh. The other states' tariff hours come from the Odisha and Jammu and Kashmir tariff orders for 2026. The plant itself (240 tonnes a month, two 650 kW furnaces, auxiliary loads and shifts) and the upgrade prices are our team's assumptions. No real plant data is used.

## Demo video link, 3 to 5 minutes

To do: the unlisted YouTube link, recorded from [`video-script.md`](video-script.md).

## Live demo, app or website link, if any

https://urjanetra.onrender.com

The free server sleeps when nobody is using it, so the first visit can take about a minute. Everyone who opens it shares one demo, and "Reset demo" brings back the story.

## Source code repository link

https://github.com/lucifer-135/urjanetra

## Presentation deck upload (PDF, max 15 slides)

Upload `UrjaNetra_Phase2_Deck.pdf` from the project folder: 14 slides, with the working prototype (slide 9) and its results in simulation (slide 11). The deck and its PowerPoint source are kept out of git.

## Screenshots or photos of the prototype (Zip file)

Upload `docs/submission/UrjaNetra_screenshots.zip`: the 20 images in [`screenshots/`](screenshots), taken from the hosted demo on 25 November 2026. The zip is not in git; rebuild it from that folder if it is missing. `npm run screenshots` in `frontend/` retakes the images. The images in the folder were retaken from the Docker image on 23 December 2026, after the interface was reworked, so a zip made before that date holds the earlier screens.

## The problem today, with numbers or evidence where possible

Industry uses 35 to 40% of India's energy, and energy makes up 15 to 30% of production cost in energy-intensive small and medium factories (Challenge 04 brief). Motor-driven systems use about 70% of industrial electricity (Powerline). Sampled Indian foundries use 700 to 750 kWh per tonne against a norm of 620 (Indian Foundry Congress), and auditors in the Kolhapur foundry cluster report that operational and maintenance changes can save 9 to 45% of energy (Down To Earth). Most of these plants have one utility meter and a monthly bill. They cannot see which machine wasted energy, how scheduling changed the bill, or what to fix first, and they cannot prove a saving to a lender. Owners also worry that saving energy will cost output or quality.

## Results achieved or expected, and how they were measured

We measured seven targets with one command (`urjanetra eval`) on the 16-week simulated story. The evaluation compares the story with a counterfactual run of the same plant without any changes, and reads the simulator's answer key, which UrjaNetra itself never sees. All seven targets are met in simulation.

- The baseline model's error on held-out days was 2.36% CV(RMSE), against a target of at most 10%.
- All five everyday losses were recommended in the first days of week 5, with estimates within 5% of the true values, and there were 0.17 false alerts a week.
- The motor-health score warned 16 days before the worn bearing would have reached its alarm level.
- On planned days, 4.42% of furnace energy fell in peak hours, against a target of at most 12%, and every plan kept every hard limit.
- The verified saving was within 1.34% of the true saving.
- The quality guardrail marked the designed quality problem as Drifts within 3 working days, and no savings were counted on those days.
- In weeks 13 to 16, plant energy per tonne was 11.38% below the adjusted baseline, with output at 100% of plan and the rejection rate at 3.97% against a baseline of 3.90%.

565 automated tests (375 for the backend, 190 for the dashboard) check the code on every change. A pilot plant would measure the real results.

## Key success metric and the improvement shown

Plant energy per tonne of liquid metal, compared with an adjusted baseline while output and quality hold. In the simulation's last four weeks it was 11.38% below the adjusted baseline, with output on plan and the rejection rate held. This is a simulation result that follows from our calibration. A pilot plant will measure the real value.

## Cost to build the prototype, and estimated cost to scale

The prototype cost ₹0 to ₹3,500 in cash. The software is open source, hosting on Render and GitHub is free, WhatsApp test messages fall within the free monthly allowance, and an optional bench meter would cost about ₹2,500. The team spent about 250 person-hours. To scale, the Pro hardware kit is estimated at ₹1.54 lakh per plant including installation (vendor quotes are pending), with running costs of about ₹350 to ₹900 per plant a month for cloud hosting, a 4G connection and WhatsApp messages. The proposed monthly fee of ₹12,000 covers these running costs.

## Business model or revenue/cost model, if any

We plan three offers. The Starter offer for micro units is a ₹50,000 kit with a ₹3,000 monthly fee and may pay back in about 7.6 months. The Pro offer for foundries is a ₹1.54 lakh kit with a ₹12,000 monthly fee and may pay back in about 2 months, even if only half of the projected energy saving is realised. A zero-capital offer lets an energy service company fund the kit in return for a share of the verified savings over three years. The verified savings also support a loan under the Bureau of Energy Efficiency's ADEETIE scheme, which needs at least 10% verified energy savings, and UrjaNetra already prints that loan pack. These payback figures are projections from our model plant.

## Plan for next steps: who will use it and how it will be rolled out

Owners, production supervisors and machine operators of small foundries will use it first. From January to June 2027 we plan a pilot with five foundries in one cluster: a four-week baseline, then twelve weeks of live use with measurement and verification. The pilot's goal is at least 10% lower energy per tonne with output and rejects held. From July 2027 to 2028 we plan to reach about 300 plants in three clusters with energy service companies and ADEETIE finance. In 2029 and 2030 we plan to extend to textiles, ceramics and food processing through machine builders.

## Broader impact (social, environmental, or economic), if any

If 10,000 small and medium factories each saved 10% of about 600 MWh a year, they would save about 0.6 TWh and 0.44 million tonnes of CO2 a year, worth about ₹450 crore a year (projection). Owners and workers may gain from lower costs and fewer breakdowns, and distribution companies from lower peak demand and a better power factor. The carbon report gives buyers per-product carbon data, which metal exporters need under the EU's carbon border adjustment mechanism (CBAM).
