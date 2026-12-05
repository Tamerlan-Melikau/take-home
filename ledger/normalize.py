"""Normalization, validation and duplicate detection."""

from __future__ import annotations

from collections.abc import Iterable

from .models import Anomaly, RawRecord, Trade


def normalize(raw: RawRecord) -> Trade | Anomaly:
    """Convert a raw row into a typed trade or a single-reason anomaly."""
    raise NotImplementedError


def normalize_all(records: Iterable[RawRecord]) -> tuple[list[Trade], list[Anomaly]]:
    """Normalize all parsers' output, preserving source order."""
    raise NotImplementedError


def deduplicate(trades: Iterable[Trade]) -> tuple[list[Trade], list[Anomaly]]:
    """Keep the first trade and flag later copies within the duplicate window."""
    raise NotImplementedError
