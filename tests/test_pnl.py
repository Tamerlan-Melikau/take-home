from datetime import datetime, timezone
from decimal import Decimal

import pytest

from ledger.models import AnomalyReason, SourceRef, Side, Trade
from ledger.pnl import compute_pnl


def trade(
    row: int,
    side: Side,
    quantity: str,
    price: str,
    fee: str,
    *,
    broker: str = "A",
    ticker: str = "AAPL",
    minute: int = 0,
) -> Trade:
    price_decimal = Decimal(price)
    fee_decimal = Decimal(fee)
    return Trade(
        source=SourceRef(broker, f"broker_{broker.lower()}.csv", row, ""),
        executed_at_utc=datetime(2026, 1, 1, 10, minute, tzinfo=timezone.utc),
        ticker=ticker,
        side=side,
        quantity=Decimal(quantity),
        price=price_decimal,
        currency="USD",
        fee=fee_decimal,
        price_usd=price_decimal,
        fee_usd=fee_decimal,
        fx_rate=Decimal(1),
        fx_date=datetime(2026, 1, 1, tzinfo=timezone.utc).date(),
    )


def test_fifo_across_brokers_and_fees() -> None:
    trades = [
        trade(1, Side.BUY, "10", "100", "1", broker="A", minute=0),
        trade(1, Side.BUY, "10", "110", "1", broker="B", minute=1),
        trade(2, Side.SELL, "15", "120", "2", broker="B", minute=2),
    ]

    rows, anomalies = compute_pnl(trades)

    assert anomalies == []
    assert len(rows) == 1
    row = rows[0]
    assert row.buys == 2
    assert row.sells == 1
    assert row.quantity_bought == Decimal("20")
    assert row.quantity_sold == Decimal("15")
    assert row.open_quantity == Decimal("5")
    assert row.fees_usd == Decimal("4")
    assert row.realized_pnl_usd == Decimal("246")


def test_sell_exceeding_holdings_is_flagged() -> None:
    trades = [
        trade(1, Side.BUY, "10", "100", "1"),
        trade(2, Side.SELL, "15", "120", "2"),
    ]

    rows, anomalies = compute_pnl(trades)

    row = rows[0]
    assert row.quantity_sold == Decimal("15")
    assert row.open_quantity == Decimal("0")
    assert row.realized_pnl_usd == Decimal("197")
    assert len(anomalies) == 1
    assert anomalies[0].reason is AnomalyReason.SELL_EXCEEDS_HOLDINGS
    assert anomalies[0].source.source_row == 2


def test_open_position_still_subtracts_fees() -> None:
    rows, anomalies = compute_pnl([trade(1, Side.BUY, "10", "100", "1.5")])

    assert anomalies == []
    assert rows[0].sells == 0
    assert rows[0].open_quantity == Decimal("10")
    assert rows[0].fees_usd == Decimal("1.5")
    assert rows[0].realized_pnl_usd == Decimal("-1.5")


def test_rows_are_sorted_by_ticker() -> None:
    trades = [
        trade(1, Side.BUY, "1", "10", "0", ticker="MSFT"),
        trade(2, Side.BUY, "1", "20", "0", ticker="AAPL"),
    ]

    rows, _ = compute_pnl(trades)

    assert [row.ticker for row in rows] == ["AAPL", "MSFT"]


def test_pnl_requires_fx_enrichment() -> None:
    incomplete = Trade(
        source=SourceRef("A", "broker_a.csv", 1, ""),
        executed_at_utc=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ticker="AAPL",
        side=Side.BUY,
        quantity=Decimal("1"),
        price=Decimal("10"),
        currency="USD",
        fee=Decimal("0"),
    )

    with pytest.raises(ValueError, match="enriched"):
        compute_pnl([incomplete])
