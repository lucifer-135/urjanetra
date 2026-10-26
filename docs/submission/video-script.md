# Demo video script

Target length: 4 minutes 15 seconds (the limit is 4 minutes 30 seconds). Record at 1920 × 1080, 30 frames per second, with OBS Studio, from the local server so the figures match [`docs/results/`](../results/results.md). The voice-over is in English. Hindi alerts appear on screen with English subtitles. The "Simulated data" notice must stay visible in every shot.

Before recording:

- Run `uv run urjanetra seed` and `uv run urjanetra serve` in `backend/`, and `npm run dev` in `frontend/`.
- Set the browser to 1920 × 1080 at 100% zoom, with no other tabs or bookmarks showing.
- Use only the numbers in this script; they come from the frozen results report.

| # | Time | Screen and action | Voice-over |
|---|---|---|---|
| 1 | 0:00–0:20 | Overview, day 66, Supervisor. Hold on the "Simulated data" notice. | "This is UrjaNetra, an energy co-pilot for small Indian factories. Everything you will see runs on a simulated foundry: no real plant data is used, and every screen says so." |
| 2 | 0:20–0:40 | Same screen; point at the SEC ruler. | "A small foundry usually sees its energy use only on one monthly bill. The owner cannot see which machine wasted energy, and cannot prove a saving to a lender. UrjaNetra measures energy per machine and per tonne, finds waste, asks a supervisor before anything changes, and counts a saving only when output and quality hold." |
| 3 | 0:40–0:55 | Dock: Chapters, then "Day 1". Overview shows the learning phase. | "On day 1, the meters are installed. UrjaNetra spends four weeks learning this plant's normal pattern, and it does not recommend any changes yet." |
| 4 | 0:55–1:10 | Chapter "Day 7". Alerts as Supervisor: the compressor information alarm. | "On day 7, the compressor was left running all Sunday. During the learning weeks, UrjaNetra only informs the supervisor, so the baseline reflects the plant's usual behaviour." |
| 5 | 1:10–1:50 | Chapter "Day 29". Approvals: the holding-time recommendation, its evidence and the limit it was checked against. Then Alerts in English: the approval message with 1, 2, 3. | "On day 29, the improvement phase starts. UrjaNetra proposes changes, and each one shows the expected kilowatt-hours and rupees saved per day. Before the supervisor sees a recommendation, the system checks it against every hard limit it could affect: metal chemistry, delivery dates, the demand limit or safety. For the holding-time target, that is the metal chemistry and the tapping temperature. The supervisor can approve it on the dashboard or by replying 1 on WhatsApp." |
| 6 | 1:50–2:10 | Chapter "Day 32". Melting plan: usual pattern against the proposed plan, peak share and limit margins. | "On day 32, the plant follows its first Time-of-Day melting plan. The plan moves melting out of the expensive evening peak and into cheaper solar hours, while it keeps within the crew, mould and demand limits." |
| 7 | 2:10–2:25 | Chapter "Day 38". Energy: the compressed-air step at 14:20. | "On day 38, a compressed-air hose bursts at 14:20. The compressor's load rises, and UrjaNetra recommends a repair within the same shift." |
| 8 | 2:25–2:45 | Chapter "Day 49". Alerts as Operator, in Hindi, with the reply "1". Subtitle the Hindi. | "On day 49, the sand plant was left running on a Sunday. The operator receives a message in Hindi, switches the machine off, and replies 1." |
| 9 | 2:45–3:00 | Chapter "Day 66". Machines: the sand mixer motor in Warning, with days to the alarm level. | "On day 66, the bearing of the sand mixer motor is wearing out. In the simulation, UrjaNetra warned 16 days before the motor would have reached the alarm level, which leaves time to repair it in a planned stop." |
| 10 | 3:00–3:30 | Chapter "Day 82". Savings: the guardrail timeline turning to Drifts, the hatched "Not counted" days, then Holds again. | "On day 82, a stricter holding-time target had been approved, and rejected castings of SG iron increased. Within three working days, the quality guardrail marked the change as Drifts. The savings on those days are not counted, and UrjaNetra proposed returning to the previous target. A saving counts only when output and quality hold." |
| 11 | 3:30–3:55 | Chapter "Day 112". Savings: totals, the Verified chip and baseline accuracy. | "Day 112 is the end of the 16 weeks. In the simulation's last four weeks, energy per tonne was 11.1 percent below the adjusted baseline, while output stayed on plan and the rejection rate held. The verified saving agrees with the simulator's own record of the true saving to within 0.24 percent." |
| 12 | 3:55–4:15 | README with the live demo link; then a phone at 390 px on Overview. | "All seven of our targets are met in simulation. You can try the demo at urjanetra dot onrender dot com. Next, we plan to measure these results in a pilot with five foundries. Thank you." |

## Subtitles for the Hindi alert (scene 8)

The sand plant is running on a non-working day (since 06:00). There is no production, but it is drawing power. Please switch it off if it is not needed. Reply 1 when done, 2 if you cannot do it now, 3 if you need help.

## Optional scenes, if time allows

- **Offline edge path (about 20 seconds):** the Docker Compose demo from [`edge-demo.md`](edge-demo.md). Cut the gateway's uplink, show the local alarm at 10:14, reconnect, and show every minute arriving.
- **Live mode (about 15 seconds):** switch to Live, press "+1 hour" and approve a recommendation.

## Checks before upload

- Length is at most 4 minutes 30 seconds.
- The simulated-data statement is in the first 20 seconds.
- Every figure said aloud appears in [`docs/results/results.md`](../results/results.md).
- Upload to YouTube as unlisted, then open the link in a private browser window.
