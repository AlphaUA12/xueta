"""Command-line interface for Relay Core."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from relay_core import __version__


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="relay",
        description="Local orchestration relay for AI coding agents.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser(
        "status",
        help="Show the current Relay Core implementation status.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "status":
        print(
            "Relay Core: Python scaffold is ready. The Continuation Contract model and "
            "local JSON persistence are implemented. Orchestration is not implemented yet; "
            "Redactor, worktree management, provider adapters, and verification are "
            "not implemented."
        )
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
