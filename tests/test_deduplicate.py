from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from ledger.models import SourceRef, Side, Trade
from ledger.normalize import deduplicate, normalize_all
from ledger.parsers import parse_all

DATA = Path(__file__).resolve().parents[1] / "data"


def base_trade() -> Trade:
    return Trade(
        source=SourceRef("A", "synthetic.csv", 1, ""),
        executed_at_utc=datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc),
        ticker="AAPL",
        side=Side.BUY,
        quantity=Decimal("1"),
        price=Decimal("10"),
        currency="USD",
        fee=Decimal("0"),
    )


def test_real_data_duplicate_count_and_sources() -> None:
    trades, _ = normalize_all(parse_all(DATA))
    kept, anomalies = deduplicate(trades)

    assert len(trades) == 165
    assert len(kept) == 159
    assert len(anomalies) == 6
    assert {
        (anomaly.source.broker, anomaly.source.source_row) for anomaly in anomalies
    } == {("A", 8), ("A", 43), ("A", 49), ("C", 7), ("C", 9), ("C", 10)}


def test_one_second_boundary_is_inclusive() -> None:
    first = base_trade()
    close = replace(
        first,
        source=SourceRef("A", "synthetic.csv", 2, ""),
        executed_at_utc=first.executed_at_utc + timedelta(seconds=1),
    )
    far = replace(
        first,
        source=SourceRef("A", "synthetic.csv", 3, ""),
        executed_at_utc=first.executed_at_utc + timedelta(seconds=2),
    )
    other_broker = replace(
        first,
        source=SourceRef("B", "synthetic.csv", 4, ""),
    )

    kept, anomalies = deduplicate([first, close, far, other_broker])

    assert [trade.source.source_row for trade in kept] == [1, 3, 4]
    assert [anomaly.source.source_row for anomaly in anomalies] == [2]


def test_more_than_one_second_is_not_a_duplicate() -> None:
    first = base_trade()
    later = replace(
        first,
        source=SourceRef("A", "synthetic.csv", 2, ""),
        executed_at_utc=first.executed_at_utc + timedelta(seconds=1, microseconds=1000),
    )

    kept, anomalies = deduplicate([first, later])

    assert len(kept) == 2
    assert anomalies == []
