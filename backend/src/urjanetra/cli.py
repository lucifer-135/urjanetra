"""Command-line entry point for the UrjaNetra backend."""

import argparse
import json
from importlib.metadata import version
from pathlib import Path

import uvicorn

from urjanetra.api.app import create_app
from urjanetra.runtime.story import seed_story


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

    openapi = commands.add_parser("openapi", help="write the OpenAPI schema as JSON")
    openapi.add_argument("--out", type=Path, required=True, help="file to write")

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
        uvicorn.run(create_app(), host=args.host, port=args.port)
        return 0
    if args.command == "openapi":
        schema = json.dumps(create_app().openapi(), indent=2, ensure_ascii=False)
        # LF line endings on every platform, so CI on Linux can compare the committed file.
        args.out.write_text(schema + "\n", encoding="utf-8", newline="\n")
        print(f"Wrote {args.out}")
        return 0

    parser.print_help()
    return 0
