import csv
from datetime import date, datetime, timezone
from decimal import Decimal

from ledger.models import Anomaly, AnomalyReason, PnlRow, Side, SourceRef, Trade
from ledger.writers import (
    ANOMALY_HEADER,
    LEDGER_HEADER,
    PNL_HEADER,
    write_anomalies,
    write_ledger,
    write_pnl,
)


def sample_trade() -> Trade:
    return Trade(
        source=SourceRef("B", "broker_b.csv", 2, "raw,line"),
        executed_at_utc=datetime(2026, 4, 1, tzinfo=timezone.utc),
        ticker="ASML",
        side=Side.BUY,
        quantity=Decimal("78"),
        price=Decimal("1179.46"),
        currency="EUR",
        fee=Decimal("82.80"),
        price_usd=Decimal("1368.759429035627"),
        fee_usd=Decimal("96.095123"),
        fx_rate=Decimal("1.160496692584426"),
        fx_date=date(2026, 4, 1),
    )


def test_write_ledger_formats_decimals_and_timestamp(tmp_path) -> None:
    path = tmp_path / "ledger.csv"
    write_ledger(path, [sample_trade()])

    rows = list(csv.reader(path.open(encoding="utf-8")))
    assert rows[0] == LEDGER_HEADER
    assert rows[1] == [
        "B-2",
        "B",
        "2026-04-01T00:00:00Z",
        "ASML",
        "BUY",
        "78",
        "1179.46",
        "EUR",
        "82.80",
        "1368.7594",
        "96.0951",
        "1.160497",
        "2026-04-01",
        "broker_b.csv",
        "2",
    ]


def test_write_pnl_rounds_money(tmp_path) -> None:
    path = tmp_path / "pnl.csv"
    row = PnlRow(
        ticker="ASML",
        buys=1,
        sells=0,
        quantity_bought=Decimal("78"),
        quantity_sold=Decimal("0"),
        realized_pnl_usd=Decimal("-96.095"),
        fees_usd=Decimal("96.095"),
        open_quantity=Decimal("78"),
    )

    write_pnl(path, [row])

    rows = list(csv.reader(path.open(encoding="utf-8")))
    assert rows[0] == PNL_HEADER
    assert rows[1] == ["ASML", "1", "0", "78", "0", "-96.10", "96.10", "78"]


def test_write_anomalies_keeps_raw_text(tmp_path) -> None:
    path = tmp_path / "anomalies.csv"
    anomaly = Anomaly(SourceRef("A", "broker_a.csv", 8, "a,b"), AnomalyReason.DUPLICATE)

    write_anomalies(path, [anomaly])

    rows = list(csv.reader(path.open(encoding="utf-8")))
    assert rows[0] == ANOMALY_HEADER
    assert rows[1] == ["broker_a.csv", "8", "duplicate", "a,b"]
