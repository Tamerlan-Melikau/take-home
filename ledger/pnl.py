"""FIFO P&L across all brokers."""

from __future__ import annotations

from collections import Counter, defaultdict, deque
from collections.abc import Sequence
from decimal import Decimal

from .models import Anomaly, AnomalyReason, PnlRow, Side, Trade


def compute_pnl(trades: Sequence[Trade]) -> tuple[list[PnlRow], list[Anomaly]]:
    ordered = sorted(trades, key=lambda trade: (trade.executed_at_utc, trade.trade_id))

    lots: dict[str, deque[list[Decimal]]] = defaultdict(deque)
    buys: Counter[str] = Counter()
    sells: Counter[str] = Counter()
    bought: dict[str, Decimal] = defaultdict(Decimal)
    sold: dict[str, Decimal] = defaultdict(Decimal)
    fees: dict[str, Decimal] = defaultdict(Decimal)
    realized: dict[str, Decimal] = defaultdict(Decimal)
    anomalies: list[Anomaly] = []

    for trade in ordered:
        if trade.price_usd is None or trade.fee_usd is None:
            raise ValueError("trades must be enriched with FX before P&L")

        ticker = trade.ticker
        fees[ticker] += trade.fee_usd

        if trade.side == Side.BUY:
            buys[ticker] += 1
            bought[ticker] += trade.quantity
            lots[ticker].append([trade.quantity, trade.price_usd])
            continue

        sells[ticker] += 1
        sold[ticker] += trade.quantity
        remaining = trade.quantity

        while remaining > 0 and lots[ticker]:
            lot = lots[ticker][0]
            matched = min(remaining, lot[0])
            realized[ticker] += matched * (trade.price_usd - lot[1])
            lot[0] -= matched
            remaining -= matched
            if lot[0] == 0:
                lots[ticker].popleft()

        if remaining > 0:
            anomalies.append(Anomaly(trade.source, AnomalyReason.SELL_EXCEEDS_HOLDINGS))

    rows: list[PnlRow] = []
    for ticker in sorted(set(buys) | set(sells)):
        open_quantity = sum((lot[0] for lot in lots[ticker]), Decimal(0))
        rows.append(
            PnlRow(
                ticker=ticker,
                buys=buys[ticker],
                sells=sells[ticker],
                quantity_bought=bought[ticker],
                quantity_sold=sold[ticker],
                realized_pnl_usd=realized[ticker] - fees[ticker],
                fees_usd=fees[ticker],
                open_quantity=open_quantity,
            )
        )

    return rows, anomalies
