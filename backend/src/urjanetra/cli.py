"""Command-line entry point for the UrjaNetra backend."""

import argparse
import asyncio
import json
import logging
import threading
from datetime import time
from importlib.metadata import version
from pathlib import Path

import uvicorn

from urjanetra.api.app import create_app
from urjanetra.domain.config import load_meter_map, load_plant_config, load_tariff_config
from urjanetra.domain.time import day_start_ts, minutes_since_midnight
from urjanetra.edge.gateway import Gateway, LocalAlarms, run_gateway
from urjanetra.edge.modbus_meter import emulated_meters, tcp_meters
from urjanetra.edge.mqtt_publisher import MqttPublisher
from urjanetra.edge.outbox import Outbox
from urjanetra.edge.plant_process import PlantFeed, run_plant
from urjanetra.eval.evaluate import evaluate
from urjanetra.eval.report import write_report
from urjanetra.runtime.story import seed_story
from urjanetra.sim.engine import PlantSimulator
from urjanetra.sim.scenario import load_scenario


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="urjanetra", description="UrjaNetra backend tools.")
    # A plain flag instead of argparse's "version" action, which raises SystemExit,
    # so that main() always returns an exit code to its caller.
    parser.add_argument("--version", action="store_true", help="print the version and exit")
    commands = parser.add_subparsers(dest="command")

    seed = commands.add_parser("seed", help="seed the story and its counterfactual databases")
    seed.add_argument("--seed", type=int, default=42, help="random seed (default 42)")
    seed.add_argument("--scenario", default="demo", help="scenario name (default demo)")
    seed.add_argument("--out", type=Path, default=Path("data"), help="output folder")
    seed.add_argument("--days", type=int, help="seed only the first N days, for quick checks")

    serve = commands.add_parser("serve", help="run the API and the dashboard")
    serve.add_argument("--host", default="127.0.0.1", help="address to listen on")
    serve.add_argument("--port", type=int, default=8000, help="port to listen on")

    plant = commands.add_parser(
        "plant", help="run the emulated plant behind Modbus TCP meters (edge demo)"
    )
    plant.add_argument("--host", default="127.0.0.1", help="address the meters listen on")
    plant.add_argument(
        "--day",
        type=int,
        default=113,
        help="simulated day to start on (default 113, after the story)",
    )
    plant.add_argument("--time", default="09:50", help="plant time to start at (default 09:50)")
    plant.add_argument(
        "--minute-seconds", type=float, default=2.0, help="real seconds per simulated minute"
    )
    plant.add_argument("--seed", type=int, default=42, help="random seed (default 42)")
    plant.add_argument("--scenario", default="demo", help="scenario name (default demo)")

    edge = commands.add_parser(
        "edge", help="run the edge gateway: poll the meters and publish over MQTT"
    )
    edge.add_argument("--meters-host", default="127.0.0.1", help="host of the Modbus meters")
    edge.add_argument("--mqtt-url", default="mqtt://127.0.0.1:1883", help="the MQTT broker")
    edge.add_argument(
        "--outbox", type=Path, default=Path("data/outbox.sqlite"), help="outbox database file"
    )
    edge.add_argument("--plant-id", default="demo-foundry-a", help="plant id in the MQTT topic")
    edge.add_argument("--gateway-id", default="gw-1", help="gateway id in the MQTT topic")

    openapi = commands.add_parser("openapi", help="write the OpenAPI schema as JSON")
    openapi.add_argument("--out", type=Path, required=True, help="file to write")

    evaluation = commands.add_parser("eval", help="measure targets R1-R7 and write the report")
    evaluation.add_argument(
        "--data", type=Path, default=Path("data"), help="folder with the seeded story"
    )
    evaluation.add_argument(
        "--out", type=Path, default=Path("../docs/results"), help="folder for the report"
    )

    args = parser.parse_args(argv)
    if args.version:
        print(f"urjanetra {version('urjanetra')}")
        return 0
    if args.command == "seed":
        report = seed_story(args.out, seed=args.seed, scenario=args.scenario, days=args.days)
        print(
            f"Seeded {report.days} days in {report.seconds:.1f} s: "
            f"{report.story_path} and {report.counterfactual_path}"
        )
        return 0
    if args.command == "serve":
        _configure_logging()
        uvicorn.run(create_app(), host=args.host, port=args.port)
        return 0
    if args.command == "plant":
        _configure_logging()
        _run_plant(args)
        return 0
    if args.command == "edge":
        _configure_logging()
        _run_edge(args)
        return 0
    if args.command == "openapi":
        schema = json.dumps(create_app().openapi(), indent=2, ensure_ascii=False)
        # LF line endings on every platform, so CI on Linux can compare the committed file.
        args.out.write_text(schema + "\n", encoding="utf-8", newline="\n")
        print(f"Wrote {args.out}")
        return 0

    if args.command == "eval":
        results = evaluate(args.data)
        json_path, markdown_path = write_report(results, args.out)
        for target in results.targets:
            outcome = "met" if target.passed else "NOT MET"
            print(f"{target.id} {outcome}: {target.value:.2f} {target.unit}")
        print(f"Wrote {json_path} and {markdown_path}")
        return 0 if all(target.passed for target in results.targets) else 1

    parser.print_help()
    return 0


def _configure_logging() -> None:
    """Timestamped INFO logs, so the edge demo shows what each process is doing."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    # pymodbus reports every failed connection attempt; the gateway's own warnings say enough.
    logging.getLogger("pymodbus").setLevel(logging.ERROR)


def _run_plant(args: argparse.Namespace) -> None:
    plant = load_plant_config()
    meters = emulated_meters(load_meter_map())
    simulator = PlantSimulator(plant, load_tariff_config(), load_scenario(args.scenario), args.seed)
    start_ts = day_start_ts(args.day) + minutes_since_midnight(time.fromisoformat(args.time)) * 60
    feed = PlantFeed(meters, simulator, plant)
    try:
        asyncio.run(run_plant(meters, feed, start_ts, args.minute_seconds, args.host))
    except KeyboardInterrupt:
        pass


def _run_edge(args: argparse.Namespace) -> None:
    meters = tcp_meters(load_meter_map(), args.meters_host)
    args.outbox.parent.mkdir(parents=True, exist_ok=True)
    outbox = Outbox(args.outbox)
    topic = f"urjanetra/{args.plant_id}/{args.gateway_id}/readings"
    publisher = MqttPublisher(args.mqtt_url, topic, client_id=f"urjanetra-{args.gateway_id}")
    gateway = Gateway(meters, outbox, publisher, LocalAlarms(load_plant_config()))
    try:
        # The first meter's clock is the plant's time.
        run_gateway(gateway, meters[0].read_clock, threading.Event())
    except KeyboardInterrupt:
        pass
    finally:
        publisher.close()
        outbox.close()
        for meter in meters:
            meter.close()
