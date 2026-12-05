from collections import Counter
from pathlib import Path

from ledger.parsers import (
    parse_all,
    parse_broker_a,
    parse_broker_b,
    parse_broker_c,
)

DATA = Path(__file__).resolve().parents[1] / "data"


def test_parse_all_counts_and_order() -> None:
    records = list(parse_all(DATA))

    assert len(records) == 172
    assert dict(Counter(record.source.broker for record in records)) == {
        "A": 63,
        "B": 54,
        "C": 55,
    }
    assert [record.source.broker for record in records[:2]] == ["A", "A"]
    assert records[-1].source.broker == "C"


def test_broker_a_preserves_physical_line_numbers_and_skips_blanks() -> None:
    records = list(parse_broker_a(DATA / "broker_a.csv"))

    assert len(records) == 63
    assert records[0].source.source_row == 2
    assert records[0].fields["symbol"] == "AAPL"
    assert {36, 37}.isdisjoint({record.source.source_row for record in records})
    assert 38 in {record.source.source_row for record in records}


def test_broker_b_keeps_raw_values_for_normalization() -> None:
    records = list(parse_broker_b(DATA / "broker_b.csv"))

    assert len(records) == 54
    assert records[0].fields["ticker"] == "ASML.NL"
    assert records[0].fields["price"] == "1 179,46"
    assert records[10].fields["ticker"] == " sap.de "


def test_broker_c_counts_fills_across_orders() -> None:
    records = list(parse_broker_c(DATA / "broker_c.json"))

    assert len(records) == 55
    assert records[0].source.source_row == 1
    assert records[-1].source.source_row == 55
    assert records[0].fields["ticker"] == "MSFT"
    assert records[0].fields["quantity"] == "34"
    assert '"order_id":"C-1001"' in records[0].source.raw
