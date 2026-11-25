# Demo video script

Target length: about 4 minutes 39 seconds (the form allows 3 to 5 minutes). The times below assume a speaking pace of about 145 words a minute; adjust them to the real clip lengths. The voice-over is generated with ElevenLabs, one clip per scene, and the screen recording is cut to fit each clip. Hindi alerts appear on screen with English subtitles. The "Simulated data" notice must stay visible in every shot.

## Before recording the screen

- Run the demo from the Docker image, so the figures match [`docs/results/`](../results/results.md) and nobody else changes the demo while you record. From the repository root, build it once with `docker build -f deploy/Dockerfile -t urjanetra .`, then run `docker run --rm -p 7860:7860 urjanetra` and open http://localhost:7860. The hosted demo at https://urjanetra.onrender.com shows the same figures, but other visitors share it.
- Record at 1920 × 1080, 30 frames per second, with OBS Studio. Set the browser to 100% zoom, with no other tabs or bookmarks showing.
- Jump between days with "Chapters" in the demo dock at the bottom. Switch roles with "Viewing as" at the top.
- Use only the figures in this script. They come from the frozen results report and from the story itself.
- "Chapters" opens each day at its end (24:00). Scenes 4 and 7 need an earlier time, so move the clock with the API instead, from PowerShell:

  ```powershell
  Invoke-RestMethod -Method Post -Uri http://localhost:7860/api/sim/seek -ContentType application/json -Body '{"day": 29, "time": "09:00"}'
  ```

  Then reload the page. For scene 7 use `{"day": 49, "time": "06:30"}`.
- Record scene 7 last. Replying needs Live mode, and Story mode comes back only with "Reset demo".

## Generating the voice-over in ElevenLabs

- Model: Eleven Multilingual v2. It reads the `<break time="0.6s" />` tags in the text below as short pauses. Eleven v3 does not read these tags, so remove them if you use v3.
- Voice: a calm, clear voice with an Indian English accent, from the Voice Library. Keep the same voice for every scene.
- Settings: stability about 50%, similarity about 75%, style 0%, speaker boost on, speed 1.0.
- Paste one scene's narration at a time and download it as `01.mp3`, `02.mp3` and so on. Separate clips are easier to line up with the screen recording, and a mistake only needs one scene again.
- The text is written for speech. "UrjaNetra" is spelled "Oorja Netra" so the voice says it right, and units, times and decimals are written out in words. Do not paste the scene headings.
- Listen to each clip once. If a word comes out wrong, respell it in the text the way it sounds and generate that clip again.

## Scenes

| # | Time | Screen and action |
|---|---|---|
| 1 | 0:00–0:19 | Home, Supervisor. Hold on the "Simulated data" notice, then click "Choose where to start" and show the three role cards. |
| 2 | 0:19–0:47 | Overview, day 66: the headline sentence, then the energy-per-tonne ruler. |
| 3 | 0:47–1:08 | Chapter "Day 1": Overview in the learning phase. Then chapter "Day 7": Alerts as Supervisor, the compressor information alarm. |
| 4 | 1:08–1:41 | Day 29 at 09:00 (see above): Approvals. The holding-time recommendation, its evidence, "Limits checked" and "If you approve". Then Alerts in English: the approval message with replies 1, 2 and 3. |
| 5 | 1:41–2:03 | Chapter "Day 32": Melting plan. The usual pattern against the plan, then "Under another state's tariff hours" with Odisha chosen. |
| 6 | 2:03–2:16 | Chapter "Day 38": Energy, the compressor's step at 14:20. |
| 7 | 2:16–2:35 | Recorded last. Day 49 at 06:30 (see above): Alerts as Operator, "Your tasks" with the Hindi message. Click "Try it in Live mode", then "1 Done". Show the subtitle below, then press "Reset demo". |
| 8 | 2:35–2:53 | Chapter "Day 66": Machines, the sand mixer motor in Warning. |
| 9 | 2:53–3:17 | Chapter "Day 82": Savings. The guardrail timeline turning to Drifts, the hatched "Not counted" days, then Holds again. |
| 10 | 3:17–3:41 | Chapter "Day 88": Energy, the "Power factor and maximum demand" panel. Tap "Power factor" to show its explanation. Then Approvals, Decided tab: the APFC panel repair. |
| 11 | 3:41–4:16 | Chapter "Day 112": Savings totals and the Verified chip. Then the carbon report, the energy-efficiency loan pack and Upgrades, a few seconds each. |
| 12 | 4:16–4:39 | A phone-width window on Overview as Owner, showing the owner's tabs. End on the live demo link. |

## Narration

### Scene 1

```text
This is Oorja Netra, an energy co-pilot for small Indian factories. <break time="0.5s" /> Everything in this video runs on a simulated foundry. No real plant data is used, and every screen says so. <break time="0.5s" /> You can start as the owner, the supervisor, or the operator.
```

### Scene 2

```text
A small foundry usually sees its energy use only on one monthly bill. The owner can't tell which machine wasted power, or prove a saving to a lender. <break time="0.6s" /> Oorja Netra measures every machine each minute, and works out the energy for each tonne of metal. It finds waste, asks the supervisor before anything changes, and counts a saving only when output and quality hold.
```

### Scene 3

```text
On day one, the meters are installed. For four weeks, Oorja Netra learns how this plant normally runs. <break time="0.5s" /> On day seven, the compressor is left on all Sunday. During these learning weeks it only informs the supervisor, so the baseline reflects the plant's usual behaviour.
```

### Scene 4

```text
On day twenty-nine, the improvement phase starts. Each recommendation shows the expected saving in kilowatt-hours and rupees per day, the evidence behind it, and the limits it was checked against, such as metal chemistry and tapping temperature. <break time="0.6s" /> The screen also says what an approval sets off: a work instruction to the operator in Hindi, then three working days of quality checks before any saving counts. <break time="0.5s" /> The supervisor can approve here, or reply one on WhatsApp.
```

### Scene 5

```text
On day thirty-two, the plant follows its first Time-of-Day melting plan. The solver moves melting out of the evening peak and into cheaper solar hours, while it stays within the crew, mould and demand limits. <break time="0.5s" /> The same day can also be planned under Odisha's or Jammu and Kashmir's tariff hours.
```

### Scene 6

```text
On day thirty-eight, a compressed-air hose bursts at twenty past two in the afternoon. The compressor's load jumps, and Oorja Netra asks for a repair within the same shift.
```

### Scene 7

```text
On day forty-nine, the sand plant is left running on a Sunday. <break time="0.4s" /> The operator gets the message in Hindi on WhatsApp. It also appears in the operator's task list, with three reply buttons. The operator switches the machine off, and replies one.
```

### Scene 8

```text
On day sixty-six, the bearing of the sand mixer motor starts to wear. In the simulation, the health score warned sixteen days before the motor would have reached its alarm level. That leaves time to repair it in a planned stop.
```

### Scene 9

```text
By day eighty-two, a stricter holding-time target is in place, and rejected castings start to rise. <break time="0.5s" /> Within three working days, the quality guardrail marks the change as Drifts. Those days are not counted as savings, and Oorja Netra proposes going back to the previous target. <break time="0.5s" /> A saving counts only when output and quality hold.
```

### Scene 10

```text
On day eighty-eight, the capacitor panel that corrects the power factor fails. The power factor drops below zero point nine five. That raises the electricity bill, even though the machines do the same work. <break time="0.5s" /> Oorja Netra catches the fault the same morning, and proposes a repair worth about four thousand one hundred rupees a day.
```

### Scene 11

```text
Day one hundred and twelve ends the sixteen weeks. <break time="0.5s" /> In the last four weeks, energy per tonne was eleven point four percent below the adjusted baseline, with output on plan and rejects held. The verified saving agrees with the simulator's true saving to within one point three percent. <break time="0.6s" /> The owner can print a verified savings report, a carbon report for each product for export buyers, and a loan pack for the Bureau of Energy Efficiency's interest subsidy scheme.
```

### Scene 12

```text
Each person sees their own screens first: the owner, the supervisor, and the operator. <break time="0.5s" /> All seven of our targets are met in simulation. You can try the live demo at the link on screen. <break time="0.5s" /> Next, we plan a pilot with five foundries, to measure these results in real plants. Thank you.
```

## Subtitles for the Hindi alert (scene 7)

The sand plant is running on a non-working day (since 06:00). There is no production, but it is drawing power. Please switch it off if it is not needed. Reply 1 when done, 2 if it must stay on, 3 if you need help.

## Optional scene, if time allows

Offline edge path (about 20 seconds): the Docker Compose demo from [`edge-demo.md`](edge-demo.md). Cut the gateway's uplink, show the local alarm, reconnect, and show every minute arriving.

## Checks before upload

- The video is between 3 and 5 minutes long.
- The simulated-data statement is in the first 20 seconds.
- Every figure said aloud appears in [`docs/results/results.md`](../results/results.md) or on the screen in that scene.
- Upload to YouTube as unlisted, then open the link in a private browser window.
