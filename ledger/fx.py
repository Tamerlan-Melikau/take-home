"""ECB/Frankfurter FX rates and trade enrichment."""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from typing import Protocol

from .models import Trade

JsonFetcher = Callable[[str, float], object]


class FxError(RuntimeError):
    """Raised when FX rates cannot be fetched or resolved."""


@dataclass(frozen=True, slots=True)
class FxRate:
    """USD per one unit of the requested currency on a specific ECB date."""

    rate: Decimal
    rate_date: date


class FxProvider(Protocol):
    """Minimal rate source used by the pipeline and replaced in tests."""

    def prefetch(self, start: date, end: date, currencies: Iterable[str]) -> None: ...

    def rate_for(self, currency: str, on_date: date) -> FxRate: ...


def _default_fetcher(url: str, timeout: float) -> object:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "take-home-ledger/0.1"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


class FrankfurterFxProvider:
    """Fetches one date range from https://api.frankfurter.dev/v1.

    The API returns foreign-currency units per one USD (base=USD), so all
    non-USD rates are inverted to obtain USD per one unit of the trade currency.
    """

    BASE_URL = "https://api.frankfurter.dev/v1"

    def __init__(self, *, timeout: float = 20.0, fetcher: JsonFetcher | None = None) -> None:
        self._timeout = timeout
        self._fetcher = fetcher or _default_fetcher
        self._rates: dict[date, dict[str, Decimal]] = {}
        self._rate_dates: list[date] = []
        self._currencies: set[str] = set()
        self._prefetched_start: date | None = None
        self._prefetched_end: date | None = None

    def prefetch(self, start: date, end: date, currencies: Iterable[str]) -> None:
        if start > end:
            raise ValueError("FX range start must not be after end")

        wanted = {currency.upper() for currency in currencies if currency.upper() != "USD"}
        if not wanted:
            self._prefetched_start = start
            self._prefetched_end = end
            return

        covered = (
            self._prefetched_start is not None
            and self._prefetched_end is not None
            and self._prefetched_start <= start
            and end <= self._prefetched_end
            and wanted <= self._currencies
        )
        if covered:
            return

        query = urllib.parse.urlencode(
            {"base": "USD", "symbols": ",".join(sorted(wanted))}
        )
        url = f"{self.BASE_URL}/{start.isoformat()}..{end.isoformat()}?{query}"

        try:
            payload = self._fetcher(url, self._timeout)
        except (OSError, ValueError) as exc:
            raise FxError(f"failed to fetch FX rates: {exc}") from exc

        if not isinstance(payload, Mapping):
            raise FxError("unexpected FX response")
        raw_rates = payload.get("rates")
        if not isinstance(raw_rates, Mapping):
            raise FxError("FX response contains no rates")

        parsed: dict[date, dict[str, Decimal]] = {}
        for day_text, day_rates in raw_rates.items():
            if not isinstance(day_text, str) or not isinstance(day_rates, Mapping):
                continue
            try:
                day = date.fromisoformat(day_text)
            except ValueError:
                continue

            converted: dict[str, Decimal] = {}
            for currency, value in day_rates.items():
                code = str(currency).upper()
                if code == "USD":
                    continue
                try:
                    rate = Decimal(str(value))
                except Exception:
                    continue
                if rate <= 0:
                    continue
                converted[code] = Decimal(1) / rate
            if converted:
                parsed[day] = converted

        if not parsed:
            raise FxError("FX response contains no usable rates")

        self._rates = parsed
        self._rate_dates = sorted(parsed)
        self._currencies = wanted
        self._prefetched_start = start
        self._prefetched_end = end

    def rate_for(self, currency: str, on_date: date) -> FxRate:
        code = currency.upper()
        if code == "USD":
            return FxRate(Decimal(1), on_date)

        if not self._rates:
            raise FxError("FX rates were not prefetched")

        for day in reversed(self._rate_dates):
            if day <= on_date and code in self._rates[day]:
                return FxRate(self._rates[day][code], day)

        raise FxError(f"no {code} rate on or before {on_date.isoformat()}")


def enrich_with_fx(trades: Iterable[Trade], provider: FxProvider) -> list[Trade]:
    """Fill price_usd, fee_usd, fx_rate and fx_date for every trade."""

    items = list(trades)
    if not items:
        return []

    start = min(trade.executed_at_utc.date() for trade in items) - timedelta(days=7)
    end = max(trade.executed_at_utc.date() for trade in items)
    currencies = {trade.currency for trade in items if trade.currency != "USD"}
    provider.prefetch(start, end, currencies)

    enriched: list[Trade] = []
    for trade in items:
        if trade.currency == "USD":
            fx = FxRate(Decimal(1), trade.executed_at_utc.date())
        else:
            fx = provider.rate_for(trade.currency, trade.executed_at_utc.date())

        enriched.append(
            replace(
                trade,
                price_usd=trade.price * fx.rate,
                fee_usd=trade.fee * fx.rate,
                fx_rate=fx.rate,
                fx_date=fx.rate_date,
            )
        )
    return enriched
