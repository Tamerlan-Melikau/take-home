"""Normalization, validation and duplicate detection."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from .models import (
    Anomaly,
    AnomalyReason,
    RawRecord,
    Side,
    Trade,
)

KNOWN_CURRENCIES = frozenset({"USD", "EUR", "PLN", "CHF", "GBP"})

# Exchange suffixes seen in broker exports. The list is explicit so that a real
# class suffix such as BRK.B is not mistaken for an exchange.
EXCHANGE_SUFFIXES = frozenset(
    {
        "US", "NL", "DE", "CH", "PL", "UK", "GB", "EU", "FR", "IT", "ES",
        "JP", "HK", "CA", "AU", "BR", "MX", "ZA", "SE", "NO", "DK", "FI",
        "BE", "AT", "IE", "PT", "GR", "TR", "RU", "IN", "CN", "KR", "TW",
        "SG",
    }
)

SIDE_MAP = {
    "BUY": Side.BUY,
    "B": Side.BUY,
    "SELL": Side.SELL,
    "S": Side.SELL,
}


def _parse_date(fields: Mapping[str, object], broker: str) -> datetime:
    key = "date" if broker in {"A", "B"} else "executed_at"
    value = fields.get(key)
    if value is None or not str(value).strip():
        raise ValueError("missing date")

    text = str(value).strip()
    if broker == "A":
        parsed = datetime.strptime(text, "%m/%d/%Y")
    elif broker == "B":
        parsed = datetime.strptime(text, "%d.%m.%Y")
    else:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _parse_decimal(value: object, *, decimal_comma: bool) -> Decimal:
    if value is None:
        raise InvalidOperation
    text = str(value).strip().replace("\u00a0", "").replace(" ", "")
    if not text:
        raise InvalidOperation
    if decimal_comma:
        text = text.replace(",", ".")
    return Decimal(text)


def _normalize_ticker(value: object) -> str:
    ticker = str(value).strip().upper() if value is not None else ""
    if "." in ticker:
        head, _, suffix = ticker.rpartition(".")
        if head and suffix in EXCHANGE_SUFFIXES:
            ticker = head
    return ticker


def normalize(raw: RawRecord) -> Trade | Anomaly:
    """Convert a raw row into a typed trade or a single-reason anomaly."""

    fields = raw.fields
    broker = raw.source.broker

    if not fields:
        return Anomaly(raw.source, AnomalyReason.UNPARSEABLE_NUMBER)

    try:
        executed_at = _parse_date(fields, broker)
    except (ValueError, TypeError):
        return Anomaly(raw.source, AnomalyReason.BAD_DATE)

    ticker = _normalize_ticker(fields.get("ticker") or fields.get("symbol"))
    if not ticker:
        return Anomaly(raw.source, AnomalyReason.MISSING_TICKER)

    side_value = str(fields.get("side") or "").strip().upper()
    side = SIDE_MAP.get(side_value)
    if side is None:
        return Anomaly(raw.source, AnomalyReason.BAD_SIDE)

    decimal_comma = broker == "B"
    try:
        quantity = _parse_decimal(fields.get("quantity"), decimal_comma=decimal_comma)
        price = _parse_decimal(fields.get("price"), decimal_comma=decimal_comma)
        fee_value = fields.get("fee")
        fee = (
            Decimal(0)
            if fee_value is None or not str(fee_value).strip()
            else _parse_decimal(fee_value, decimal_comma=decimal_comma)
        )
    except (InvalidOperation, ValueError):
        return Anomaly(raw.source, AnomalyReason.UNPARSEABLE_NUMBER)

    if quantity <= 0:
        return Anomaly(raw.source, AnomalyReason.NON_POSITIVE_QUANTITY)
    if price <= 0:
        return Anomaly(raw.source, AnomalyReason.NON_POSITIVE_PRICE)

    currency_value = fields.get("currency")
    currency = (
        "USD"
        if broker == "A" and not currency_value
        else str(currency_value or "").strip().upper()
    )
    if currency not in KNOWN_CURRENCIES:
        return Anomaly(raw.source, AnomalyReason.UNKNOWN_CURRENCY)

    return Trade(
        source=raw.source,
        executed_at_utc=executed_at,
        ticker=ticker,
        side=side,
        quantity=quantity,
        price=price,
        currency=currency,
        fee=fee,
    )


def normalize_all(records: Iterable[RawRecord]) -> tuple[list[Trade], list[Anomaly]]:
    """Normalize all parsers' output, preserving source order."""

    trades: list[Trade] = []
    anomalies: list[Anomaly] = []
    for raw in records:
        result = normalize(raw)
        if isinstance(result, Trade):
            trades.append(result)
        else:
            anomalies.append(result)
    return trades, anomalies


def deduplicate(trades: Iterable[Trade]) -> tuple[list[Trade], list[Anomaly]]:
    """Keep the first trade and flag later copies within the duplicate window."""

    kept: list[Trade] = []
    anomalies: list[Anomaly] = []

    for trade in trades:
        is_duplicate = any(
            trade.source.broker == other.source.broker
            and trade.ticker == other.ticker
            and trade.side == other.side
            and trade.quantity == other.quantity
            and trade.price == other.price
            and abs((trade.executed_at_utc - other.executed_at_utc).total_seconds()) <= 1
            for other in kept
        )
        if is_duplicate:
            anomalies.append(Anomaly(trade.source, AnomalyReason.DUPLICATE))
        else:
            kept.append(trade)

    return kept, anomalies
