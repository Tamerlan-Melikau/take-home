"""Domain models shared by the ledger pipeline."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Literal

Broker = Literal["A", "B", "C"]


class Side(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class AnomalyReason(str, Enum):
    DUPLICATE = "duplicate"
    BAD_DATE = "bad_date"
    MISSING_TICKER = "missing_ticker"
    NON_POSITIVE_QUANTITY = "non_positive_quantity"
    NON_POSITIVE_PRICE = "non_positive_price"
    UNKNOWN_CURRENCY = "unknown_currency"
    BAD_SIDE = "bad_side"
    UNPARSEABLE_NUMBER = "unparseable_number"
    SELL_EXCEEDS_HOLDINGS = "sell_exceeds_holdings"


@dataclass(frozen=True, slots=True)
class SourceRef:
    """Where a record came from and how to point back to it."""

    broker: Broker
    source_file: str
    source_row: int
    raw: str


@dataclass(frozen=True, slots=True)
class RawRecord:
    """A parser output before normalization and validation."""

    source: SourceRef
    fields: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class Trade:
    """A normalized trade. FX fields are filled in before FIFO processing."""

    source: SourceRef
    executed_at_utc: datetime
    ticker: str
    side: Side
    quantity: Decimal
    price: Decimal
    currency: str
    fee: Decimal
    price_usd: Decimal | None = None
    fee_usd: Decimal | None = None
    fx_rate: Decimal | None = None
    fx_date: date | None = None

    @property
    def trade_id(self) -> str:
        return f"{self.source.broker}-{self.source.source_row}"


@dataclass(frozen=True, slots=True)
class Anomaly:
    """A dropped or flagged row with a single reason code."""

    source: SourceRef
    reason: AnomalyReason


@dataclass(frozen=True, slots=True)
class PnlRow:
    """One row of the per-ticker FIFO P&L report."""

    ticker: str
    buys: int
    sells: int
    quantity_bought: Decimal
    quantity_sold: Decimal
    realized_pnl_usd: Decimal
    fees_usd: Decimal
    open_quantity: Decimal
