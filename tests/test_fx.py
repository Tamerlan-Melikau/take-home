from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from ledger.fx import (
    FxError,
    FxRate,
    FrankfurterFxProvider,
    enrich_with_fx,
)
from ledger.models import SourceRef, Side, Trade
from ledger.normalize import deduplicate, normalize_all
from ledger.parsers import parse_all

DATA = Path(__file__).resolve().parents[1] / "data"


def make_trade(
    *,
    currency: str,
    price: str = "100",
    fee: str = "2",
    executed_at: datetime = datetime(2026, 4, 6, 10, 0, tzinfo=timezone.utc),
) -> Trade:
    return Trade(
        source=SourceRef("C", "synthetic.json", 1, ""),
        executed_at_utc=executed_at,
        ticker="TEST",
        side=Side.BUY,
        quantity=Decimal("1"),
        price=Decimal(price),
        currency=currency,
        fee=Decimal(fee),
    )


class FakeFx:
    def __init__(self) -> None:
        self.prefetch_args: tuple[date, date, set[str]] | None = None

    def prefetch(self, start: date, end: date, currencies) -> None:
        self.prefetch_args = (start, end, set(currencies))

    def rate_for(self, currency: str, on_date: date) -> FxRate:
        return FxRate(Decimal("1.1"), date(2026, 4, 2))


def test_enrich_with_fx_uses_rate_and_keeps_usd() -> None:
    provider = FakeFx()
    eur = make_trade(currency="EUR")
    usd = make_trade(currency="USD", price="50", fee="1")

    enriched = enrich_with_fx([eur, usd], provider)

    assert enriched[0].price_usd == Decimal("110")
    assert enriched[0].fee_usd == Decimal("2.2")
    assert enriched[0].fx_rate == Decimal("1.1")
    assert enriched[0].fx_date == date(2026, 4, 2)

    assert enriched[1].price_usd == Decimal("50")
    assert enriched[1].fee_usd == Decimal("1")
    assert enriched[1].fx_rate == Decimal("1")
    assert enriched[1].fx_date == date(2026, 4, 6)

    assert provider.prefetch_args == (date(2026, 3, 30), date(2026, 4, 6), {"EUR"})


def test_frankfurter_inverts_base_usd_and_falls_back_to_earlier_date() -> None:
    calls: list[str] = []
    payload = {
        "amount": 1.0,
        "base": "USD",
        "rates": {
            "2026-04-02": {"EUR": 0.8, "PLN": 4.0},
            "2026-04-07": {"EUR": 0.9, "PLN": 4.5},
        },
    }

    def fetcher(url: str, timeout: float) -> object:
        calls.append(url)
        return payload

    provider = FrankfurterFxProvider(fetcher=fetcher)
    provider.prefetch(date(2026, 3, 26), date(2026, 4, 7), {"EUR", "PLN"})

    rate = provider.rate_for("EUR", date(2026, 4, 6))

    assert rate.rate == Decimal("1.25")
    assert rate.rate_date == date(2026, 4, 2)
    assert len(calls) == 1
    assert "base=USD" in calls[0]
    assert "EUR" in calls[0]


def test_usd_rate_is_always_one() -> None:
    provider = FrankfurterFxProvider(fetcher=lambda url, timeout: {"rates": {}})

    rate = provider.rate_for("USD", date(2026, 4, 6))

    assert rate == FxRate(Decimal(1), date(2026, 4, 6))


def test_missing_earlier_rate_raises() -> None:
    payload = {"rates": {"2026-04-07": {"EUR": 0.9}}}
    provider = FrankfurterFxProvider(fetcher=lambda url, timeout: payload)
    provider.prefetch(date(2026, 3, 26), date(2026, 4, 7), {"EUR"})

    with pytest.raises(FxError):
        provider.rate_for("EUR", date(2026, 4, 6))


class ConstantFx:
    def prefetch(self, start: date, end: date, currencies) -> None:
        return None

    def rate_for(self, currency: str, on_date: date) -> FxRate:
        rates = {
            "EUR": Decimal("1.1"),
            "PLN": Decimal("0.25"),
            "CHF": Decimal("1.25"),
            "GBP": Decimal("1.3"),
        }
        return FxRate(rates[currency], on_date)


def test_enrich_real_data_after_deduplication() -> None:
    trades, _ = normalize_all(parse_all(DATA))
    kept, _ = deduplicate(trades)

    enriched = enrich_with_fx(kept, ConstantFx())

    assert len(enriched) == 159
    assert all(trade.price_usd is not None for trade in enriched)
    assert all(trade.fee_usd is not None for trade in enriched)
