"""Broker export parsers.

Each parser yields :class:`RawRecord` objects and preserves the original raw
text plus the exact source location required by the anomaly report.
"""

from __future__ import annotations

import csv
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .models import RawRecord, SourceRef

BROKER_A_FILE = "broker_a.csv"
BROKER_B_FILE = "broker_b.csv"
BROKER_C_FILE = "broker_c.json"

BROKER_A_COLUMNS = ("date", "symbol", "side", "quantity", "price", "fee")
BROKER_B_COLUMNS = ("date", "ticker", "side", "quantity", "price", "currency", "fee")


def _read_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8-sig").splitlines()


def _csv_row(line: str, delimiter: str) -> list[str]:
    try:
        return next(csv.reader([line], delimiter=delimiter))
    except csv.Error:
        return []


def parse_broker_a(path: Path) -> Iterator[RawRecord]:
    """Yield raw rows from the US-style broker A CSV."""

    for line_number, line in enumerate(_read_lines(path), start=1):
        if line_number == 1 or not line.strip():
            continue
        row = _csv_row(line, ",")
        fields = dict(zip(BROKER_A_COLUMNS, row))
        yield RawRecord(
            source=SourceRef(
                broker="A",
                source_file=path.name,
                source_row=line_number,
                raw=line,
            ),
            fields=fields,
        )


def parse_broker_b(path: Path) -> Iterator[RawRecord]:
    """Yield raw rows from the semicolon-separated broker B CSV."""

    for line_number, line in enumerate(_read_lines(path), start=1):
        if line_number == 1 or not line.strip():
            continue
        row = _csv_row(line, ";")
        fields = dict(zip(BROKER_B_COLUMNS, row))
        yield RawRecord(
            source=SourceRef(
                broker="B",
                source_file=path.name,
                source_row=line_number,
                raw=line,
            ),
            fields=fields,
        )


def _load_orders(path: Path) -> list[Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON in {path}") from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("orders"), list):
        raise ValueError(f"broker C export must contain an 'orders' list: {path}")
    return payload["orders"]


def parse_broker_c(path: Path) -> Iterator[RawRecord]:
    """Yield one raw record per fill from the broker C JSON export."""

    fill_number = 0
    for order in _load_orders(path):
        if not isinstance(order, dict):
            continue
        fills = order.get("fills")
        if not isinstance(fills, list):
            continue

        for fill in fills:
            fill_number += 1
            fill_data = fill if isinstance(fill, dict) else {}

            raw_payload = {
                "order_id": order.get("order_id"),
                "symbol": order.get("symbol"),
                "side": order.get("side"),
                "currency": order.get("currency"),
                "fill": fill_data,
            }
            raw = json.dumps(raw_payload, ensure_ascii=False, separators=(",", ":"))

            fields: dict[str, object] = {
                "executed_at": fill_data.get("executed_at"),
                "ticker": order.get("symbol"),
                "side": order.get("side"),
                "quantity": fill_data.get("quantity"),
                "price": fill_data.get("price"),
                "currency": order.get("currency"),
                "fee": fill_data.get("fee"),
            }
            yield RawRecord(
                source=SourceRef(
                    broker="C",
                    source_file=path.name,
                    source_row=fill_number,
                    raw=raw,
                ),
                fields=fields,
            )


def parse_all(data_dir: Path) -> Iterator[RawRecord]:
    """Parse every supported broker file in a deterministic order."""

    yield from parse_broker_a(data_dir / BROKER_A_FILE)
    yield from parse_broker_b(data_dir / BROKER_B_FILE)
    yield from parse_broker_c(data_dir / BROKER_C_FILE)
