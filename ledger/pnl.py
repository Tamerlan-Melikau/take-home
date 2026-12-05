"""FIFO P&L across all brokers."""

from __future__ import annotations

from collections.abc import Sequence

from .models import Anomaly, PnlRow, Trade


def compute_pnl(trades: Sequence[Trade]) -> tuple[list[PnlRow], list[Anomaly]]:
    """Compute per-ticker FIFO P&L and flag sells that exceed holdings."""
    raise NotImplementedError
