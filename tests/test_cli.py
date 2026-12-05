import csv
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from ledger.cli import run
from ledger.fx import FxRate
from ledger.writers import ANOMALY_HEADER, LEDGER_HEADER, PNL_HEADER

DATA = Path(__file__).resolve().parents[1] / "data"


class ConstantFx:
    rates = {
        "EUR": Decimal("1.1"),
        "PLN": Decimal("0.25"),
        "CHF": Decimal("1.25"),
        "GBP": Decimal("1.3"),
    }

    def prefetch(self, start: date, end: date, currencies) -> None:
        return None

    def rate_for(self, currency: str, on_date: date) -> FxRate:
        rate_date = date(2026, 4, 2) if on_date == date(2026, 4, 6) else on_date
        return FxRate(self.rates[currency], rate_date)


def read_csv(path: Path) -> list[list[str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle))


def test_run_writes_all_reports(tmp_path) -> None:
    run(DATA, tmp_path, fx_provider=ConstantFx())

    ledger = read_csv(tmp_path / "ledger.csv")
    pnl = read_csv(tmp_path / "pnl.csv")
    anomalies = read_csv(tmp_path / "anomalies.csv")

    assert ledger[0] == LEDGER_HEADER
    assert pnl[0] == PNL_HEADER
    assert anomalies[0] == ANOMALY_HEADER
    assert len(ledger) == 160
    assert len(pnl) == 11
    assert len(anomalies) == 15


def test_ledger_is_sorted_and_contains_expected_trade(tmp_path) -> None:
    run(DATA, tmp_path, fx_provider=ConstantFx())
    rows = read_csv(tmp_path / "ledger.csv")[1:]

    keys = [(row[2], row[0]) for row in rows]
    assert keys == sorted(keys)

    a2 = next(row for row in rows if row[0] == "A-2")
    assert a2[:6] == ["A-2", "A", "2026-04-01T00:00:00Z", "AAPL", "BUY", "80"]
    assert a2[8:13] == ["1.00", "231.2900", "1.0000", "1.000000", "2026-04-01"]


def test_fx_fallback_is_used_for_holiday(tmp_path) -> None:
    run(DATA, tmp_path, fx_provider=ConstantFx())
    rows = read_csv(tmp_path / "ledger.csv")[1:]

    b5 = next(row for row in rows if row[0] == "B-5")
    assert b5[2] == "2026-04-06T00:00:00Z"
    assert b5[12] == "2026-04-02"


def test_anomaly_reasons_are_exact(tmp_path) -> None:
    run(DATA, tmp_path, fx_provider=ConstantFx())
    rows = read_csv(tmp_path / "anomalies.csv")[1:]

    counts = Counter(row[2] for row in rows)
    assert counts == {
        "duplicate": 6,
        "bad_date": 1,
        "non_positive_quantity": 1,
        "non_positive_price": 1,
        "unknown_currency": 1,
        "missing_ticker": 1,
        "unparseable_number": 1,
        "bad_side": 1,
        "sell_exceeds_holdings": 1,
    }


def test_missing_input_directory_raises(tmp_path) -> None:
    with pytest.raises(FileNotFoundError):
        run(tmp_path / "missing", tmp_path / "out", fx_provider=ConstantFx())
