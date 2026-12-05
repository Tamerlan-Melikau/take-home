"""ECB/Frankfurter FX rates and trade enrichment."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Protocol

from .models import Trade


@dataclass(frozen=True, slots=True)
class FxRate:
    """USD per one unit of the requested currency on a specific ECB date."""

    rate: Decimal
    rate_date: date


class FxProvider(Protocol):
    """Minimal rate source used by the pipeline and replaced in tests."""

    def prefetch(self, start: date, end: date, currencies: Iterable[str]) -> None: ...

    def rate_for(self, currency: str, on_date: date) -> FxRate: ...


class FrankfurterFxProvider:
    """Fetches a single date range from https://api.frankfurter.dev/v1."""

    BASE_URL = "https://api.frankfurter.dev/v1"

    def __init__(self, *, timeout: float = 20.0) -> None:
        raise NotImplementedError

    def prefetch(self, start: date, end: date, currencies: Iterable[str]) -> None:
        raise NotImplementedError

    def rate_for(self, currency: str, on_date: date) -> FxRate:
        raise NotImplementedError


def enrich_with_fx(trades: Iterable[Trade], provider: FxProvider) -> list[Trade]:
    """Fill price_usd, fee_usd, fx_rate and fx_date for every trade."""
    raise NotImplementedError
