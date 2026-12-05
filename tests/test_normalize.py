from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from ledger.models import AnomalyReason, RawRecord, Side, SourceRef, Trade
from ledger.normalize import normalize, normalize_all
from ledger.parsers import parse_all

DATA = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(scope="module")
def normalized() -> tuple[list[Trade], list]:
    return normalize_all(parse_all(DATA))


def trade_at(trades: list[Trade], broker: str, row: int) -> Trade:
    return next(
        trade
        for trade in trades
        if trade.source.broker == broker and trade.source.source_row == row
    )


def test_normalization_counts(normalized: tuple[list[Trade], list]) -> None:
    trades, anomalies = normalized

    assert len(trades) == 165
    assert len(anomalies) == 7


def test_broker_a_trade(normalized: tuple[list[Trade], list]) -> None:
    trades, _ = normalized
    trade = trade_at(trades, "A", 2)

    assert trade.ticker == "AAPL"
    assert trade.side is Side.BUY
    assert trade.quantity == Decimal("80")
    assert trade.price == Decimal("231.29")
    assert trade.fee == Decimal("1.00")
    assert trade.currency == "USD"
    assert trade.executed_at_utc == datetime(2026, 4, 1, tzinfo=timezone.utc)


def test_broker_b_trade_normalizes_decimal_comma_and_currency(
    normalized: tuple[list[Trade], list],
) -> None:
    trades, _ = normalized
    trade = trade_at(trades, "B", 2)

    assert trade.ticker == "ASML"
    assert trade.side is Side.BUY
    assert trade.quantity == Decimal("78")
    assert trade.price == Decimal("1179.46")
    assert trade.fee == Decimal("82.80")
    assert trade.currency == "EUR"


def test_broker_c_trade_and_offset_are_converted_to_utc(
    normalized: tuple[list[Trade], list],
) -> None:
    trades, _ = normalized
    first = trade_at(trades, "C", 1)
    offset_fill = trade_at(trades, "C", 6)

    assert first.ticker == "MSFT"
    assert first.quantity == Decimal("34")
    assert first.price == Decimal("411.57")
    assert first.executed_at_utc == datetime(2026, 4, 2, 11, 16, 4, tzinfo=timezone.utc)

    assert offset_fill.ticker == "AZN"
    assert offset_fill.executed_at_utc == datetime(2026, 4, 13, 10, 49, 2, tzinfo=timezone.utc)


def test_ticker_suffix_and_case_are_normalized(
    normalized: tuple[list[Trade], list],
) -> None:
    trades, _ = normalized

    assert trade_at(trades, "B", 10).ticker == "AAPL"
    assert trade_at(trades, "B", 12).ticker == "SAP"
    assert trade_at(trades, "B", 50).ticker == "SAP"


def test_class_suffix_is_preserved() -> None:
    raw = RawRecord(
        source=SourceRef("B", "synthetic.csv", 1, ""),
        fields={
            "date": "01.01.2026",
            "ticker": "BRK.B",
            "side": "Buy",
            "quantity": "1",
            "price": "1,00",
            "currency": "USD",
            "fee": "0",
        },
    )
    result = normalize(raw)

    assert isinstance(result, Trade)
    assert result.ticker == "BRK.B"


def test_anomaly_reasons(normalized: tuple[list[Trade], list]) -> None:
    _, anomalies = normalized
    by_source = {
        (anomaly.source.broker, anomaly.source.source_row): anomaly.reason
        for anomaly in anomalies
    }

    assert by_source[("A", 33)] is AnomalyReason.BAD_DATE
    assert by_source[("A", 45)] is AnomalyReason.NON_POSITIVE_QUANTITY
    assert by_source[("B", 15)] is AnomalyReason.NON_POSITIVE_PRICE
    assert by_source[("B", 40)] is AnomalyReason.UNKNOWN_CURRENCY
    assert by_source[("B", 42)] is AnomalyReason.MISSING_TICKER
    assert by_source[("C", 19)] is AnomalyReason.UNPARSEABLE_NUMBER
    assert by_source[("C", 24)] is AnomalyReason.BAD_SIDE
