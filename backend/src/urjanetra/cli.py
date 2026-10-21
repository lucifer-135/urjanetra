"""Command-line entry point for the UrjaNetra backend."""

import argparse
from importlib.metadata import version


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="urjanetra", description="UrjaNetra backend tools.")
    # A plain flag instead of argparse's "version" action, which raises SystemExit,
    # so that main() always returns an exit code to its caller.
    parser.add_argument("--version", action="store_true", help="print the version and exit")
    args = parser.parse_args(argv)

    if args.version:
        print(f"urjanetra {version('urjanetra')}")
        return 0

    parser.print_help()
    return 0
