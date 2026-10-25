# Edge demo: no data lost while the link is down

This demo shows stage 3 of the kit (PRD.md F15). The gateway keeps polling the meters while its
uplink is cut. It also keeps its local alarm working. When the link comes back, every minute
reaches the server, in order and once.

All data is simulated. The meters are emulated Modbus TCP meters that show the plant
simulator's readings. The simulated plant runs on day 113, the day after the seeded story, so
the demo's readings do not mix with the story's. One simulated minute takes 2 seconds.

## What runs

`deploy/compose.yaml` starts four services:

| Service | What it does |
|---|---|
| `plant` | The plant simulator behind 7 emulated Modbus TCP meters (ports 5020 to 5026). |
| `edge` | The edge gateway. It polls the meters every simulated minute, keeps an outbox and raises local alarms. It publishes batches over MQTT with QoS 1. |
| `mosquitto` | The MQTT broker. |
| `app` | The backend. It ingests the batches and serves the API on `http://127.0.0.1:8001`. |

The gateway reaches the meters over the `field` network and the broker over the `uplink`
network. Cutting the uplink leaves the meters connected, as a lost 4G link would.

## Steps

Run every command from the repository root. Docker Desktop must be running.

1. Start the broker and the backend.

   ```bash
   docker compose -f deploy/compose.yaml up -d mosquitto app
   ```

   The first start installs the Python packages and seeds the story, which takes about
   5 minutes. Wait until the backend log says `Uvicorn running`:

   ```bash
   docker compose -f deploy/compose.yaml logs -f app
   ```

2. Start the plant and the gateway, and follow the gateway's log.

   ```bash
   docker compose -f deploy/compose.yaml up -d plant edge
   ```

   ```bash
   docker compose -f deploy/compose.yaml logs -f plant edge
   ```

   On the first start each service installs its packages first. The plant log shows
   `Plant time Monday 27 April 09:50` when the plant starts, and again every 15 simulated
   minutes.

3. Cut the gateway's uplink straight away, before 10:00 plant time (20 seconds after the start).

   ```bash
   docker network disconnect urjanetra-edge_uplink urjanetra-edge-edge-1
   ```

   The gateway logs `Broker unreachable, batches stay in the outbox`. It keeps polling the
   meters.

4. Watch the local alarm. The compressor stays on in the 10:00 break. At 10:14 plant time, about
   48 seconds after the start, the gateway logs:

   ```text
   Local alarm W-AIR-BREAK: The compressor is running during the break (since 10:00): 19.0 kW.
   ```

   The uplink is still cut, so the alarm works without the server. If the alarm came before the
   cut, restart the plant to begin again at 09:50; minutes the server already has are skipped.

   ```bash
   docker compose -f deploy/compose.yaml restart plant
   ```

5. Wait as long as you like (for example 10 minutes), then reconnect the uplink.

   ```bash
   docker network connect urjanetra-edge_uplink urjanetra-edge-edge-1
   ```

   Within a few seconds the gateway sends the batches from its outbox, oldest first, and logs
   `Sent ... batches that waited in the outbox`. The backend logs `Stored a batch` for each
   one.

6. Check that no minute is missing. This asks the API for the compressor's readings on day 113
   from 09:50, and counts the minutes and the gaps.

   ```bash
   curl -s "http://127.0.0.1:8001/api/energy/series?from=1777263600&to=1777314600&channels=AIR&as_of=1777314600" | uv run --project backend python -c "import json, sys; ts = json.load(sys.stdin)['series'][0]['ts']; print(len(ts), 'minutes,', sum(b - a != 60 for a, b in zip(ts, ts[1:])), 'gaps')"
   ```

   The answer has 0 gaps, and the number of minutes matches the plant time in the plant's log.

7. Stop the demo. The volumes stay, so the next start is quick; `down -v` deletes them, and the
   next start seeds the story again.

   ```bash
   docker compose -f deploy/compose.yaml down
   ```

## Automated check

`backend/tests/edge/test_end_to_end.py` checks the same promise against the running stack. It
listens to the broker as the backend does, stops the broker for two simulated minutes, starts it
again, and checks that ten consecutive minutes all arrive, each exactly once.

```bash
docker compose -f deploy/compose.yaml up -d
```

```bash
uv run --project backend pytest backend/tests/edge/test_end_to_end.py -m integration -v
```

Without the stack, the test is skipped.

## Why no data is lost

- The gateway stores every minute's readings in a SQLite outbox before it sends them. A batch
  leaves the outbox only after the broker has acknowledged it.
- After a break in the link, the gateway sends the waiting batches oldest first.
- The backend keeps a persistent session at the broker, and the broker keeps its sessions on
  disk. Batches sent while the backend is reconnecting are held for it.
- Ingestion skips readings it already has. A batch that is sent twice is stored once.

## Limits

- The meters are emulated. Their register map is modelled on a PowerLogic PM5000-class meter.
  It must be checked against the vendor's register list before anyone claims compatibility. The
  meter clock register is particular to the emulator.
- Only total active power goes through the edge path; motor vibration and temperature do not.
- The broker allows anonymous access on 127.0.0.1 only. A plant deployment needs TLS and
  credentials for each gateway.
- The demo's readings go into the store, but the dashboard's story clock stays at the seeded
  story, so the dashboard does not show them.
