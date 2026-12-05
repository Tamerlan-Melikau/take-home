"""Command-line entry point for the ledger pipeline."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ledger",
        description="Merge broker exports into ledger, P&L and anomaly reports.",
    )
    parser.add_argument("--input", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, default=Path("output"))
    return parser


def run(input_dir: Path, output_dir: Path) -> None:
    """Execute the full pipeline.

    The implementation is added in the following commits; this commit defines
    the project architecture and the public boundary of the CLI.
    """
    raise NotImplementedError("pipeline is not implemented yet")


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        run(args.input, args.output)
    except NotImplementedError as exc:
        print(f"ledger: {exc}", file=sys.stderr)
        return 1
    return 0
