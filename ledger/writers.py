"""CSV writers for the three required output files."""

from __future__ import annotations

import csv
from collections.abc import Sequence
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from .models import Anomaly, PnlRow, Trade

LEDGER_HEADER = [
    "trade_id",
    "broker",
    "executed_at_utc",
    "ticker",
    "side",
    "quantity",
    "price",
    "currency",
    "fee",
    "price_usd",
    "fee_usd",
    "fx_rate",
    "fx_date",
    "source_file",
    "source_row",
]

PNL_HEADER = [
    "ticker",
    "buy",
    "sells",
    "quantity_bought",
    "quantity_sold",
    "realized_pnl_usd",
    "fees_usd",
    "open_quantity",
]

ANOMALY_HEADER = ["source_file", "source_row", "reason", "raw"]


def _plain(value: Decimal) -> str:
    return format(value, "f")


def _fixed(value: Decimal, places: int) -> str:
    quantum = Decimal(1).scaleb(-places)
    return format(value.quantize(quantum, rounding=ROUND_HALF_UP), f".{places}f")


def write_ledger(path: Path, trades: Sequence[Trade]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(LEDGER_HEADER)
        for trade in trades:
            if trade.price_usd is None or trade.fee_usd is None:
                raise ValueError("trade is missing USD enrichment")
            if trade.fx_rate is None or trade.fx_date is None:
                raise ValueError("trade is missing FX metadata")

            writer.writerow(
                [
                    trade.trade_id,
                    trade.source.broker,
                    trade.executed_at_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    trade.ticker,
                    trade.side.value,
                    _plain(trade.quantity),
                    _plain(trade.price),
                    trade.currency,
                    _plain(trade.fee),
                    _fixed(trade.price_usd, 4),
                    _fixed(trade.fee_usd, 4),
                    _fixed(trade.fx_rate, 6),
                    trade.fx_date.isoformat(),
                    trade.source.source_file,
                    trade.source.source_row,
                ]
            )


def write_pnl(path: Path, rows: Sequence[PnlRow]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(PNL_HEADER)
        for row in sorted(rows, key=lambda item: item.ticker):
            writer.writerow(
                [
                    row.ticker,
                    row.buys,
                    row.sells,
                    _plain(row.quantity_bought),
                    _plain(row.quantity_sold),
                    _fixed(row.realized_pnl_usd, 2),
                    _fixed(row.fees_usd, 2),
                    _plain(row.open_quantity),
                ]
            )


def write_anomalies(path: Path, anomalies: Sequence[Anomaly]) -> None:
    ordered = sorted(
        anomalies,
        key=lambda item: (item.source.source_file, item.source.source_row),
    )
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(ANOMALY_HEADER)
        for anomaly in ordered:
            writer.writerow(
                [
                    anomaly.source.source_file,
                    anomaly.source.source_row,
                    anomaly.reason.value,
                    anomaly.source.raw,
                ]
            )
