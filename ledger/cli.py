"""Command-line entry point for the ledger pipeline."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from .fx import FxError, FxProvider, FrankfurterFxProvider, enrich_with_fx
from .normalize import deduplicate, normalize_all
from .parsers import parse_all
from .pnl import compute_pnl
from .writers import write_anomalies, write_ledger, write_pnl


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ledger",
        description="Merge broker exports into ledger, P&L and anomaly reports.",
    )
    parser.add_argument("--input", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, default=Path("output"))
    return parser


def run(
    input_dir: Path,
    output_dir: Path,
    *,
    fx_provider: FxProvider | None = None,
) -> None:
    if not input_dir.is_dir():
        raise FileNotFoundError(f"input directory not found: {input_dir}")

    trades, anomalies = normalize_all(parse_all(input_dir))
    trades, duplicates = deduplicate(trades)
    anomalies.extend(duplicates)

    provider = fx_provider or FrankfurterFxProvider()
    trades = enrich_with_fx(trades, provider)
    trades.sort(key=lambda trade: (trade.executed_at_utc, trade.trade_id))

    pnl_rows, pnl_anomalies = compute_pnl(trades)
    anomalies.extend(pnl_anomalies)

    output_dir.mkdir(parents=True, exist_ok=True)
    write_ledger(output_dir / "ledger.csv", trades)
    write_pnl(output_dir / "pnl.csv", pnl_rows)
    write_anomalies(output_dir / "anomalies.csv", anomalies)


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        run(args.input, args.output)
    except (FxError, OSError, ValueError) as exc:
        print(f"ledger: {exc}", file=sys.stderr)
        return 1
    return 0
