# Design: UrjaNetra Phase 2 prototype

This document defines how the UrjaNetra dashboard and its WhatsApp-style alerts look, read and behave. It covers the design direction, tokens, screens, components, charts, interface text, screenshot states, motion and accessibility. Requirements live in `PRD.md`; the technical choices behind styling and charts are D17 and D18 in `DECISIONS.md`.

Numbers shown in the wireframes are illustrative. The real values come from the simulator.

## 1. Brief

- **Subject.** An energy co-pilot for an Indian induction foundry. The world of this product is molten iron, sand moulds, three shifts a day, the Time-of-Day tariff, the supervisor's shift register, WhatsApp on every phone, and money counted in lakh.
- **Audience.** The owner checks money and proof on a phone. The supervisor decides changes at a desk and on a phone. Operators read short instructions in Hindi on WhatsApp. Judges form an opinion within two minutes, mostly from the video and screenshots.
- **Primary job.** Help the supervisor approve the next change with confidence, and show the owner that the saving is real and that output and quality held.
- **Constraints.** Continuity with the deck (forest green, amber, Sora and DM Sans). Simulated data must always be labelled. Hindi text must render well. Screens must work in daylit offices, print cleanly, and look good as PNG screenshots in a PDF submission.

## 2. Design plan and review

### First pass

- **Colour:** the deck's forest green, amber and pale background, with brick red for problems.
- **Type:** Sora for headings, DM Sans for body text, and a monospace face for meter readings.
- **Layout:** a dark navigation rail and a grid of KPI cards, led by a large ₹-saved number.
- **Motifs:** rotated rubber-stamp badges ("VERIFIED", "SIMULATED") on numbers, and a phone frame that copies WhatsApp's look.

### Review against the brief, and what changed

| First-pass choice | Problem | Revised choice |
|---|---|---|
| Monospace face for readings | A common dashboard default that says nothing about foundries; it also adds a third Latin typeface. | DM Sans with tabular figures for all numbers. |
| Large ₹ number as the hero | The deck's promise is energy per tonne with output and quality held, not money alone. A big number with a small label is the default treatment. | A plain-language summary sentence followed by the SEC ruler, which shows today's value against the baseline and the target. |
| Grid of identical KPI cards | Identical rounded cards with the same shadow chop the content into equal pieces and hide what matters most. | A register layout: sections and rows, like a supervisor's shift register. White panels only where data is dense, with radius set by hierarchy. |
| Amber for warnings | Amber is also the furnace and heat colour, so a furnace chart would look like an error. | Amber means energy and heat only. Brick red means a problem. |
| Rotated stamps on every number | Noisy, hard to read, and stamps lose meaning when they are everywhere. | Straight provenance chips in sentence case. A stamp-like mark appears only as feedback when someone approves a change. |
| A copy of WhatsApp's interface | It borrows another company's brand. | A neutral chat preview with no WhatsApp logo, clearly labelled as a preview. |
| ALL-CAPS eyebrow labels from the deck | Shouting labels add noise in a dense interface. | Sentence case everywhere in the app. |
| Dark control-room theme | Supervisors work in daylit offices, and screenshots must print well. | Light theme. A dark theme is a P2 stretch goal (F23). |

### The one bold element

Boldness is spent in one place: **the day strip** (section 7). It shows the 24-hour tariff bands with every furnace heat placed on them. It is the thing judges should remember, because it shows the core idea in one picture: molten-amber heats moving into the sunny, cheaper hours. Everything around it stays quiet.

## 3. Principles

1. **The day is the canvas.** Time of day organises the product: tariff slots, shifts, breaks and heats. Screens show time from left to right in plant time.
2. **Every number says where it came from.** Each value carries a provenance label: Simulated, Projected, Verified in simulation, or Measured.
3. **One decision at a time, with its evidence beside it.** A recommendation shows what was seen, what to do, what it saves, which limits were checked, and who decides.
4. **Quiet until it matters.** Amber marks energy and heat. Brick red marks a problem. Everything else uses greens and grey-greens.
5. **Phones for owners and operators, desks for supervisors.** Overview and Alerts are designed for 390 px first. Analysis screens are designed for 1280 px.

## 4. Colour

### Base palette

| Name | Hex | Role |
|---|---|---|
| Forest | `#0F3B2C` | Text, the navigation rail, the "actual" line in charts |
| Mist | `#F6F8F4` | Page background |
| Field | `#156038` | Primary buttons, verified savings, Holds |
| Molten | `#F0A830` | Energy and heat: furnace series, heat blocks, the "now" marker on the rail |
| Brick | `#A8321E` | Problems: alarms, Drifts, peak tariff, Reject |
| Lichen | `#5C6F66` | Secondary text, captions, axis labels, baselines |

### Supporting tints

| Name | Value | Role |
|---|---|---|
| Paper | `#FFFFFF` | Panels and tables |
| Rule | `#D9E0DB` | Borders and grid lines |
| Sun band | `#F6E3A6` | Solar-hour band in the day strip and charts |
| Peak band | `#A8321E24` (Brick at 14%) | Peak-hour band |
| Field tint | `#E3EFE6` | Area of verified saving in charts |
| Holding | `#F0A830` at 55% opacity | Holding part of a heat block |

### Data series

Load groups use colours from the Okabe–Ito palette, which stays distinguishable for the common forms of colour blindness. Green and red are kept out of the series so that they keep their meaning (verified and problem).

| Series | Hex |
|---|---|
| Furnaces | `#F0A830` (Molten) |
| Compressed air | `#56B4E9` |
| Sand plant and fettling | `#CC79A7` |
| Cooling pumps | `#0072B2` |
| Lighting and misc | `#8C9A93` |

### Contrast (WCAG 2.2, calculated)

| Foreground on background | Ratio | Use |
|---|---|---|
| Forest on Mist | 11.7 : 1 | Body text |
| Lichen on Mist | 5.0 : 1 | Secondary text (AA for normal text) |
| Lichen on Paper | 5.4 : 1 | Table captions |
| Field on Paper, Paper on Field | 7.6 : 1 | Buttons and verified values |
| Brick on Mist | 6.3 : 1 | Problem text |
| Forest on Molten | 6.2 : 1 | Labels inside heat blocks |
| Molten on Mist | 1.9 : 1 | **Never use for text.** Molten is a fill colour only. |

### Tokens (Tailwind CSS 4)

```css
@theme {
  --color-forest: #0F3B2C;
  --color-mist: #F6F8F4;
  --color-field: #156038;
  --color-molten: #F0A830;
  --color-brick: #A8321E;
  --color-lichen: #5C6F66;
  --color-paper: #FFFFFF;
  --color-rule: #D9E0DB;
  --color-sun-band: #F6E3A6;
  --color-peak-band: #A8321E24;
  --color-field-tint: #E3EFE6;
  --color-series-furnace: #F0A830;
  --color-series-air: #56B4E9;
  --color-series-sand: #CC79A7;
  --color-series-pumps: #0072B2;
  --color-series-misc: #8C9A93;

  --font-display: "Sora Variable", "Sora", sans-serif;
  --font-sans: "DM Sans Variable", "DM Sans", sans-serif;
  --font-deva: "Noto Sans Devanagari", sans-serif;

  --radius-chip: 4px;
  --radius-control: 6px;
  --radius-panel: 8px;
  --radius-device: 32px;
}
```

## 5. Typography

Two Latin families carry the design, as in the deck, plus one Devanagari family for Hindi.

- **Sora** (display): the page summary sentence, section headings and KPI values. Its geometric shapes suit an instrument-like product.
- **DM Sans** (interface): body text, labels, tables, buttons and chart text.
- **Noto Sans Devanagari**: Hindi alert messages only. They appear inside the message bubbles of the alert preview and nowhere else in the dashboard. Sora and DM Sans have no Devanagari characters.

The scale follows the traditional typographic scale: 12, 14, 16, 18, 21, 24, 36 and 48 px.

| Role | Family and weight | Size / line height |
|---|---|---|
| Page summary sentence | Sora 600 | 36/44 desktop, 24/32 mobile |
| Section heading | Sora 600 | 21/28 |
| KPI value | Sora 600, tabular figures | 48/52 desktop, 36/40 mobile |
| Panel heading | DM Sans 600 | 16/24 |
| Body | DM Sans 400 | 16/24 |
| Dense table | DM Sans 400, tabular figures | 14/20 |
| Caption and axis label | DM Sans 500 | 12/16, Lichen |
| Hindi alert message | Noto Sans Devanagari 400 | 17/28 |

Rules:

- Use sentence case everywhere. Do not use ALL CAPS or extra letter spacing on labels.
- Numbers use tabular figures (`font-variant-numeric: tabular-nums`) so that columns line up. Task 20 checks that both families support this. If one does not, tables right-align numbers and use a fixed number of decimal places.
- Prose is at most 72 characters wide (`max-width: 72ch`).
- Do not colour or bold a single word inside a heading or summary sentence.
- Write a number and its unit with a space: "836 kWh/t". In sentences, spell the unit out: "836 kWh per tonne".

## 6. Layout and app shell

| Width | Navigation | Demo dock |
|---|---|---|
| 1280 px and wider | Forest rail, 232 px, with labels | Full dock, 56 px, fixed at the bottom |
| 768–1279 px | Rail collapses to 72 px icons, with labels in tooltips | Full dock |
| Below 768 px | Bottom tab bar: Overview, Approvals, Savings, Alerts, More | A "Day 66" button that opens the dock as a sheet |

- **Top bar** (64 px, Mist): plant name, simulated date and time, the mini tariff ribbon, and the role switcher.
- **Notice line** directly under the top bar on every screen: "Simulated data. Every number on this page comes from the plant simulator, not from a real factory." It links to an About panel.
- **Content:** maximum width 1360 px, 32 px side gutters on desktop and 16 px on mobile. Text is left-aligned. Numbers in tables are right-aligned.
- **Spacing scale:** 4, 8, 12, 16, 24, 32, 48 and 64 px.
- **Radius by hierarchy:** chips 4 px, buttons and inputs 6 px, panels 8 px, the phone frame 32 px. Rows and the day strip have square corners because they are measurements.
- **Elevation:** panels have no shadow; they are Paper on Mist with a 1 px Rule border. Only dialogs and popovers have a shadow.

```text
┌──────────────┬─────────────────────────────────────────────────────────────────────────┐
│ UrjaNetra    │ Demo Foundry A    Day 66 of 112, Wednesday 11 March, 14:35   Supervisor ▾ │
│              │ tariff ribbon: 00 ── 06 peak 09 ░░ solar ░░ 17 ─ 18 peak 22 ── 24  now  │
│ Overview     ├─────────────────────────────────────────────────────────────────────────┤
│ Energy       │ Simulated data. Every number on this page comes from the plant          │
│ Furnace      │ simulator, not from a real factory.                                     │
│ Approvals  1 │                                                                         │
│ Melting plan │ content                                                                 │
│ Machines     │                                                                         │
│ Savings      │                                                                         │
│ Alerts       │                                                                         │
├──────────────┴─────────────────────────────────────────────────────────────────────────┤
│ Story ▾   Play   Day 66 ━━━━━━━━━━━━━━━━━━━━━━━━━●━━━━━━━━━━━━━━ 112   Chapters   Reset │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

## 7. Signature element: the day strip

The day strip shows one plant day from 00:00 to 24:00 in plant time.

- **Bands:** peak hours (Peak band tint), solar hours (Sun band tint) and normal hours (no tint). Each band is labelled with its name and price, for example "Solar, ₹6.00 per kWh", so colour is never the only signal.
- **Lanes:** one lane per furnace (F1 and F2), 40 px tall on desktop.
- **Heat blocks:** Molten fill while melting and 55% Molten while holding, with a 1 px Forest outline. A block is labelled "H3" when it is wide enough.
- **Planned heats** (not yet started) are drawn as a dashed Forest outline with no fill.
- **Now line:** a 2 px Forest vertical line labelled "Now 14:35".
- **Tooltip:** "Heat 3 on furnace 1. SG iron, 0.98 t. Melting 52 minutes, holding 15 minutes. 652 kWh per tonne."
- **Text summary** for screen readers and under the strip on mobile: "Today: 7 heats done (2 in peak hours, 4 in solar hours, 1 in normal hours). 4 heats planned."
- **Tick labels** are at the tariff boundaries (00, 06, 09, 17, 18, 22, 24), not at even hours, because those are the times that matter for cost.
- **Mobile:** the strip scrolls sideways inside its own container and opens centred on "now". The page itself never scrolls sideways.

```text
 00         06  peak  09              solar                17  18   peak   22        24
 │          ▓▓▓▓▓▓▓▓▓▓│░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░│   │▓▓▓▓▓▓▓▓▓▓▓▓│          │
 F1  [H1]          [H3 ]  [H5 ]   [H7 ]   [H9 ]   │now     ┆H11┆                      │
 F2       [H2]        [H4 ]  [H6 ]   [H8 ]        │           ┆H10┆                   │
```

The strip appears on Overview (today), on Melting plan (usual pattern and proposed plan, one above the other) and on Energy (above the load chart). The top bar shows a mini version with the bands and the now marker only.

## 8. Screens

Each screen has a loading state (grey placeholders with the final layout), an empty state that says what will appear and when, and an error state that says what failed and what to do.

### 8.1 Overview (`/`, default for Owner and Supervisor)

Purpose: answer "How is the plant doing, and does anything need me?"

```text
This week the plant used 836 kWh per tonne of liquid metal,
9.8% below its adjusted baseline. Output and rejects held.

Energy per tonne (plant)    600     700     800   ▲ 830     900  ● 928
                            ├───────┼───────┼─────■─┼───────┼────┤
                                         this week 836   target   baseline
                                                    (Projected)

Today: tariff hours and furnace heats
[ day strip ]

Waiting for your decision                       Verified saving so far
Replace the sand mixer bearing on Sunday        ₹3,40,000
  Avoids a likely breakdown in about 9 days.    Verified in simulation
                                    [Review]    Guardrails: Holds
```

- The summary sentence is generated from the data and always mentions output and rejects.
- The SEC ruler shows the baseline, the target (labelled Projected, because it comes from the deck) and this week's value.
- "Waiting for your decision" lists at most 3 items, sorted by ₹ per day. Owners see the list without action buttons and with the note "Only the supervisor can approve changes."
- Empty state: "No decisions are waiting. New recommendations appear after each shift."

### 8.2 Energy by machine (`/energy`)

Purpose: show where the energy went. The day strip sits above a stacked area chart of the five load groups (15-minute data, or 1-minute data when one day is selected), with tariff bands behind it and a line for the demand limit. A table below lists kWh, ₹ and share for each load group. A date picker selects a day or a week.

### 8.3 Furnace heats (`/furnace`)

Purpose: show furnace practice. It contains a table of heats (heat, furnace, alloy, charge in tonnes, holding minutes, lid-open minutes, kWh per tonne compared with expected) and a scatter chart of kWh per tonne against holding minutes, with the target and best-quartile lines. Heats above target are marked with a Brick outline and the text "Above target".

### 8.4 Approvals (`/approvals`, Supervisor)

Purpose: decide one change at a time. Tabs: Waiting, Postponed, Decided. The list on the left is sorted by ₹ per day. The detail pane on the right shows the evidence, the expected effect, the limits checked, the approval level, the history and the decision buttons.

```text
Waiting (5)   Postponed (1)   Decided (12)
┌──────────────────────────────────────┬──────────────────────────────────────────────┐
│▌Set a holding-time target of 15 min  │ Set a furnace holding-time target of 15      │
│ ₹3,300 per day      Furnace practice │ minutes                                      │
│ Repair compressed-air leaks          │                                              │
│ ₹1,900 per day      Maintenance      │ What we saw: heats this week held metal for  │
│ Follow tomorrow's melting plan       │ 31 minutes on average. The plant's best      │
│ ₹4,200 per day      Schedule         │ quarter of heats held for 18 minutes.        │
│ Charge full heats with clean scrap   │ [chart: holding minutes per heat]            │
│ ₹1,200 per day      Furnace practice │                                              │
│ Keep the lid closed during holding   │ Expected effect: 440 kWh, ₹3,300 and 320 kg  │
│ ₹600 per day        Furnace practice │ CO₂ less per day. No change to output or     │
│                                      │ quality is expected.                         │
│                                      │                                              │
│                                      │ Limits checked                               │
│                                      │ ✓ Chemistry and tapping temperature          │
│                                      │ ✓ Due dates and shift plan                   │
│                                      │ ✓ Demand limit and furnace capacity          │
│                                      │ ✓ Safety interlocks                          │
│                                      │                                              │
│                                      │ Who decides: the supervisor approves.        │
│                                      │ [Approve]   [Decide later]   [Reject]        │
└──────────────────────────────────────┴──────────────────────────────────────────────┘
```

- Reject opens a dialog that requires a reason: "Why are you rejecting this recommendation? The reason is saved in the history."
- A blocked recommendation shows the failed limit with a cross and the sentence that explains it, and it has no Approve button.
- Empty state for Waiting: "No decisions are waiting. New recommendations appear after each shift."

### 8.5 Melting plan (`/melting-plan`, Supervisor)

Purpose: compare tomorrow's proposed plan with the usual pattern and approve it.

```text
Melting plan for Thursday 5 February
Usual pattern   [ day strip: heats spread across the day ]
Proposed plan   [ day strip: heats grouped in solar hours ]

                      Usual pattern   Proposed plan   Difference
Energy cost           ₹52,000         ₹47,800         ₹4,200 less
Peak-hour share       30%             9%
Solar-hour share      35%             56%

Limit                 Value           Smallest margin
Demand limit          1,187 kW        62 kW left at 11:15
Mould store           3.0 t           0.4 t left at 08:45
Crew in shift C       3 heats         0 left
All 11 heats finish by 24:00.
                                                    [Approve plan for Thursday]
```

- If no plan is possible: "No plan meets every limit for Thursday. The demand limit of 1,187 kW is too low for 11 heats. Reduce the number of heats or raise the limit in plant settings." The usual pattern stays in force.
- If the solver stopped at its time limit: "This is the best plan found in 20 seconds. It meets every limit but may not be the cheapest possible."

### 8.6 Machine health (`/machines`)

Purpose: give maintenance time to plan. One row per motor: name, health score bar (Healthy 80–100, Watch 60–79, Warning below 60, each with its word), state, estimated days to the alarm level, and a 14-day vibration chart with the warning and alarm levels as horizontal lines. During days 1–28 every row says "Learning this motor's normal behaviour (day 12 of 28)."

### 8.7 Verified savings (`/savings`, default for Owner on phones)

Purpose: prove the saving.

```text
Verified savings, weeks 5 to 16
[ chart: daily adjusted baseline (dashed Lichen) and actual (Forest), with the
  saving area in Field tint; the guardrail-test days hatched and labelled "Not counted" ]
Guardrails  Checking ███ Holds ████████████████ Drifts ████ Holds ██████████

Avoided energy      Energy saving     Time-of-Day saving     CO₂ avoided
64,500 kWh          ₹4.8 lakh         ₹2.6 lakh              47 t
Verified in simulation. Only days that passed the guardrails are counted.

How accurate is the baseline? On days it had not seen, the model predicted daily
plant energy within 3.1% (CV(RMSE) 3.1%, NMBE 0.4%, R² 0.97).
```

### 8.8 Alerts (`/alerts`, default for Operator)

Purpose: show what each person receives on WhatsApp and let the visitor reply.

- A phone frame (390 × 780 px, 32 px radius) shows the conversation for the selected role, with a language switch labelled "English" and "Hindi". The switch changes only the text of the alert messages inside the bubbles. Reply buttons, the alert log and every other label stay in English.
- Messages from UrjaNetra sit on the left on Paper. Replies sit on the right on Field tint. The chat header reads "UrjaNetra alerts" with the plant name. There is no WhatsApp logo or WhatsApp wallpaper.
- Reply buttons under the latest message: for approvals "1 Approve", "2 Reject", "3 Decide later"; for operators "1 Done", "2 Cannot do it now", "3 Need help".
- Under the phone: "This is a preview of the WhatsApp message. No real message was sent." When F16 is on, the line says "Also sent to the team's test phones through the WhatsApp sandbox."
- Beside the phone: the alert log with time, type, recipient, language and reply.

### 8.9 Mobile overview (390 px)

```text
┌────────────────────────────────┐
│ Demo Foundry A        Owner ▾  │
│ Simulated data                 │
│ [mini tariff ribbon, now]      │
│                                │
│ This week the plant used       │
│ 836 kWh per tonne, 9.8% below  │
│ its adjusted baseline. Output  │
│ and rejects held.              │
│                                │
│ 700    800  ▲830    ●928       │
│ ├──────┼───■──┼──────┤         │
│                                │
│ Verified saving so far         │
│ ₹3,40,000                      │
│ Verified in simulation         │
│                                │
│ 1 decision is waiting          │
│ [Open approvals]               │
├────────────────────────────────┤
│ Overview  Approvals  Savings   │
│ Alerts  More                   │
└────────────────────────────────┘
```

## 9. Components

| Component | Description |
|---|---|
| `SummarySentence` | One or two generated sentences in Sora. Always mentions output and rejects when it mentions savings. |
| `SecRuler` | A horizontal scale with ticks every 50 kWh/t and labels every 100. Markers: baseline (Lichen circle), target (Field triangle, Projected chip), current value (Forest square with its value). The furnace version also shows the 620 kWh/t norm and the 700–750 kWh/t band for sampled Indian foundries. |
| `ProvenanceChip` | A 4 px radius outline chip in sentence case: "Simulated" (Lichen), "Projected" (Forest, dashed border), "Verified in simulation" (Field, with a check icon), "Measured" (Forest, solid border). |
| `SimulatedNotice` | The notice line under the top bar. It cannot be dismissed. |
| `TariffRibbon` | The mini band in the top bar, with a now marker and the current price. |
| `DayStrip` | Section 7. |
| `RecommendationRow` | Title, ₹ per day, category and status chip. The selected row has a 3 px Forest marker on its left edge, which shows selection rather than decoration. |
| `RecommendationDetail` | Evidence text and chart, expected effect, `ConstraintChecklist`, approval level, `EventHistory` and decision buttons. |
| `ConstraintChecklist` | The four hard limits, each with a check or a cross icon and a one-sentence explanation. |
| `DecisionDialog` | A Radix dialog for Reject (a reason is required) and for Reset demo (with a confirmation). |
| `EventHistory` | Every event for an item: time, role, name, what happened and the reason. |
| `MotorHealthRow` | Motor name, score bar with the state word, days to alarm and the vibration chart. |
| `GuardrailTimeline` | One cell per day: Checking (Lichen outline), Holds (Field), Drifts (Brick with diagonal hatching). Each cell has a tooltip with the reason. |
| `ChatPreview` | The phone frame, message bubbles, reply buttons and the language switch. Hindi bubbles set `lang="hi"`. |
| `DemoDock` | Story or Live switch, play and pause, step buttons in Live mode (+1 hour, +1 day), the scrubber with chapter ticks in Molten, the "Day 66 of 112" label, the chapter menu and Reset demo. |
| `RoleSwitcher` | "Viewing as: Supervisor". The About panel explains that this is not a login. |
| `Toast` | Confirms an action using the same verb as the button. |

**Buttons:** Primary is Field fill with Paper text ("Approve", "Approve plan for Thursday"). Secondary is Paper fill with Forest text and a Rule border ("Decide later"). Caution is Paper fill with Brick text and a Brick border ("Reject", "Reset demo"). Button text never ends with an arrow.

**Focus:** a 2 px Forest outline with a 2 px offset on light backgrounds, and a 2 px Molten outline on the Forest rail.

**Demo chapters** (labels in the chapter menu):

1. Day 1: The kit is installed and baseline learning starts.
2. Day 7: The compressor was left on all Sunday.
3. Day 29: Improvement starts.
4. Day 32: The first Time-of-Day melting plan.
5. Day 38: A new air leak is found.
6. Day 49: The sand plant was left on and is switched off.
7. Day 66: A bearing warning on the sand mixer motor.
8. Day 82: The guardrail catches a rise in rejects.
9. Day 112: The verified-savings report.

Chapter days follow the seeded story. If the evaluation report shows an event on a different day, update the chapter in `scenario_demo.yaml` and in this list.

## 10. Charts

All charts use Apache ECharts with a shared theme in `src/charts/theme.ts`.

- **Text:** DM Sans 12 px in Lichen. Chart titles and legends are HTML outside the canvas, so they follow the type scale and are readable by screen readers.
- **Grid lines:** Rule, horizontal only. No chart borders.
- **Axes:** units in the axis name ("kW", "kWh per tonne"). The time axis uses plant time in 24-hour format, with ticks at tariff boundaries for single days.
- **Lines:** actual values in solid Forest, 2 px; baseline in dashed Lichen; targets in dashed Field.
- **Areas:** verified saving in Field tint. Days that are not counted use diagonal Lichen hatching and the label "Not counted".
- **Tariff bands:** `markArea` with the Peak band and Sun band tints, behind the data.
- **Large series:** `sampling: "lttb"` for 1-minute data. The API sends hourly data for ranges longer than 7 days.
- **Tooltips:** values in Indian format with units, for example "AIR: 31.4 kW at 14:21".
- **Every chart has a "Show as table" switch** and a one-sentence text summary for screen readers.

## 11. Interface text and alert messages

### Voice

All interface text is in English. Hindi appears only in the body of alert messages (section 11, alert message examples), never in navigation, labels, buttons, charts, tables, reports or error messages.

The interface speaks in plain, polite, complete sentences that anyone can read once and understand. It describes what happened and what to do, in active voice. It never blames a person. Claims are careful: "expected", "estimated" and "may". Labels say what a feature does, not a catchy name.

### Vocabulary

| Use | Do not use |
|---|---|
| Approve, then the toast "Approved. The operator has been sent the instruction." | Submit, OK |
| Reject, then "Rejected. Your reason has been saved." | Dismiss, Deny |
| Decide later, then "Postponed. This will return at the start of the next shift." | Snooze |
| Mark as done, then "Marked as done at 14:52." | Complete |
| Approve plan for Thursday, then "Plan approved for Thursday 5 February." | Confirm |
| Energy per tonne (SEC) on first mention, then SEC | Efficiency score |
| Verified in simulation | Proven, Guaranteed |
| Reset demo | Clear, Wipe |

Status words: Waiting for approval, Approved, Rejected, Postponed, In effect, Checking, Holds, Drifts, Reverted, Blocked by a limit.

### Errors and empty states

- Server unreachable: "The dashboard cannot reach the demo server. If the server was asleep, it can take up to a minute to start. The page will try again automatically."
- A decision that was already made by someone else: "This recommendation was already approved by the Supervisor at 14:36. No change was made."
- Empty Approvals: "No decisions are waiting. New recommendations appear after each shift."
- Learning phase: "UrjaNetra is learning this plant's normal pattern (day 12 of 28). Recommendations start in week 5."

### Alert message examples

The Hindi text below is a draft. A native speaker on the team must review every template before the demo (`PRD.md` N6).

**Machine left running (to the operator)**

> The compressor is running during the break (since 10:05). There is no production, but it is using 22 kW. Please switch it off if it is not needed. About ₹70 is wasted in each break like this.
> Reply 1 if done, 2 if it must stay on, 3 if you need help.

> ब्रेक के दौरान कंप्रेसर चल रहा है (10:05 से)। उत्पादन बंद है, फिर भी यह 22 kW बिजली ले रहा है। अगर ज़रूरत नहीं है तो कृपया इसे बंद करें। ऐसे हर ब्रेक में लगभग ₹70 बर्बाद होते हैं।
> काम हो जाए तो 1 भेजें, चालू रखना ज़रूरी हो तो 2, मदद चाहिए तो 3।

**Recommendation for approval (to the supervisor)**

> Recommendation: set a furnace holding-time target of 15 minutes. Last week the average holding time was 31 minutes. Expected saving: about 440 kWh per day (about ₹3,300 per day). No effect on output or quality is expected. All four production limits were checked.
> Reply 1 to approve, 2 to reject, 3 to decide later.

> सुझाव: भट्ठी में धातु होल्ड करने का लक्ष्य 15 मिनट रखें। पिछले हफ्ते औसत होल्डिंग समय 31 मिनट था। अनुमानित बचत: लगभग 440 kWh प्रति दिन (लगभग ₹3,300 प्रति दिन)। उत्पादन या गुणवत्ता पर असर की उम्मीद नहीं है। उत्पादन की चारों सीमाएँ जाँच ली गई हैं।
> मंज़ूरी के लिए 1, अस्वीकार के लिए 2, बाद में तय करने के लिए 3 भेजें।

**Machine health warning (to maintenance and the supervisor)**

> Sand mixer motor: health score 52 (Warning). Vibration has risen from 1.5 to 2.7 mm/s in 10 days. At this rate it may reach the alarm level in about 9 days. Please plan a bearing check in the next scheduled shutdown on Sunday.

> सैंड मिक्सर मोटर: हेल्थ स्कोर 52 (चेतावनी)। 10 दिनों में कंपन 1.5 से बढ़कर 2.7 mm/s हो गया है। इसी दर से लगभग 9 दिनों में यह अलार्म स्तर तक पहुँच सकता है। कृपया रविवार के अगले तय शटडाउन में बेयरिंग की जाँच करवाएँ।

**Guardrail drift (to the supervisor and the owner)**

> Quality check: the rejection rate has risen to 5.6% over the last 5 working days (usual level 4.0%). Savings for these days will not be counted. The most recent process change was the 12-minute holding target on 23 March. UrjaNetra recommends going back to 15 minutes for SG iron heats.
> Reply 1 to approve going back, 2 to reject, 3 to decide later.

> गुणवत्ता जाँच: पिछले 5 कार्य दिवसों में रिजेक्शन दर बढ़कर 5.6% हो गई है (सामान्य स्तर 4.0%)। इन दिनों की बचत गिनी नहीं जाएगी। सबसे हाल का प्रक्रिया बदलाव 23 मार्च को 12 मिनट का होल्डिंग लक्ष्य था। UrjaNetra सलाह देता है कि SG आयरन हीट के लिए फिर से 15 मिनट रखें।
> पुराना लक्ष्य वापस लाने की मंज़ूरी के लिए 1, अस्वीकार के लिए 2, बाद में तय करने के लिए 3 भेजें।

### Number and time formats

- Indian grouping through `Intl.NumberFormat("en-IN")`: 2,22,800 kWh and ₹3,40,000.
- Large money in summaries: "₹4.8 lakh" and "₹450 crore".
- Rupees have no decimals at ₹1,000 and above. Percentages have one decimal place.
- Times use 24-hour plant time ("14:35"). Dates read "Wednesday 11 March" and "Day 66 of 112".

## 12. Screenshot and video states

Screenshots are taken at 1920 × 1080 (desktop) and 390 × 844 (mobile) at 100% zoom, with the "Simulated data" notice visible in every image.

| # | Screen | Sim day | Role | Must show |
|---|---|---|---|---|
| 1 | Overview | 66 | Supervisor | Summary sentence, SEC ruler, day strip with the melting plan, one decision waiting |
| 2 | Approvals | 29 | Supervisor | Holding-time recommendation with evidence and all four limits checked |
| 3 | Melting plan | 31 | Supervisor | Usual pattern and proposed plan for day 32, cost and peak share, limit margins |
| 4 | Energy by machine | 38 | Supervisor | The compressed-air step at 14:20 in the load chart |
| 5 | Furnace heats | 36 | Supervisor | Holding times before and after the 15-minute target |
| 6 | Machine health | 66 | Supervisor | Sand mixer motor in Warning with days to alarm |
| 7 | Verified savings | 90 | Owner | The guardrail-test days marked "Not counted" and the Drifts-then-Holds timeline |
| 8 | Verified savings | 112 | Owner | Final totals and baseline accuracy |
| 9 | Alerts (Hindi) | 49 | Operator | Sand plant left running, with the reply "1" |
| 10 | Alerts (English) | 29 | Supervisor | Approval message with reply buttons |
| 11 | Approvals, Decided tab | 56 | Supervisor | Rejected unusual-load alert with the reason in its history |
| 12 | Demo dock open | 1 | Supervisor | Chapter menu over the learning-phase Overview |
| 13 | Mobile Overview | 66 | Owner | Phone layout of screen 1 |
| 14 | Mobile Alerts (Hindi) | 49 | Operator | Phone layout of screen 9 |

**Video (3–5 minutes):** 1920 × 1080 at 30 frames per second, recorded with OBS Studio. The voice-over is in English. Hindi alerts appear on screen with English subtitles. The video follows the chapters in section 9, opens with the problem in one sentence, and states that all data is simulated within the first 20 seconds.

## 13. Motion

- **One orchestrated moment:** when Overview first loads in a session, the day strip fills from 00:00 to the current time in about 600 ms (ease-out), then the now line appears.
- **Feedback for actions:** when the supervisor approves, the status in the detail pane changes to "Approved by the Supervisor at 14:36" with a short press effect (scale from 1.06 to 1 over 160 ms with a Field border). This is the only stamp-like moment in the product. The row then moves from Waiting to Decided over 200 ms.
- **Live values** change without animation. A KPI that changes shows a light background flash for 300 ms.
- **No** entrance animations on sections, and no hover animations on rows or panels.
- With `prefers-reduced-motion`, every transition is instant.

## 14. Accessibility and quality floor

- Text contrast meets WCAG 2.2 AA (section 4). Molten is never used for text on light backgrounds.
- Every action works with the keyboard, in a logical order, with a visible focus ring. Radix dialogs keep focus inside while open.
- Status is never shown by colour alone: tariff bands, guardrail cells and health states all have words.
- Charts have a text summary and a "Show as table" switch.
- Hindi text sets `lang="hi"` so that screen readers and fonts handle it correctly.
- Touch targets are at least 44 × 44 px on mobile.
- At 200% browser zoom, no page scrolls sideways. Only the day strip scrolls inside its own container.
- Before submission, run a Lighthouse accessibility check in the browser on Overview, Approvals and Alerts, and fix every contrast or label issue it reports.
