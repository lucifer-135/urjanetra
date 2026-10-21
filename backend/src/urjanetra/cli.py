"""Command-line entry point for the UrjaNetra backend."""

import argparse
from importlib.metadata import version
from pathlib import Path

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

    parser.print_help()
    return 0
