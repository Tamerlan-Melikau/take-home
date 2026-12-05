"""CSV writers for the three required output files."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from .models import Anomaly, PnlRow, Trade


def write_ledger(path: Path, trades: Sequence[Trade]) -> None:
    """Write ledger.csv."""
    raise NotImplementedError


def write_pnl(path: Path, rows: Sequence[PnlRow]) -> None:
    """Write pnl.csv."""
    raise NotImplementedError


def write_anomalies(path: Path, anomalies: Sequence[Anomaly]) -> None:
    """Write anomalies.csv."""
    raise NotImplementedError
