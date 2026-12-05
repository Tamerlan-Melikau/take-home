"""Broker export parsers.

Each parser yields :class:`RawRecord` objects. No validation or normalization
happens here: the goal is only to preserve the original values and the exact
source location for later anomaly reporting.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from .models import RawRecord

BROKER_A_FILE = "broker_a.csv"
BROKER_B_FILE = "broker_b.csv"
BROKER_C_FILE = "broker_c.json"


def parse_broker_a(path: Path) -> Iterator[RawRecord]:
    """Yield raw rows from the US-style broker A CSV."""
    raise NotImplementedError


def parse_broker_b(path: Path) -> Iterator[RawRecord]:
    """Yield raw rows from the semicolon-separated broker B CSV."""
    raise NotImplementedError


def parse_broker_c(path: Path) -> Iterator[RawRecord]:
    """Yield one raw record per fill from the broker C JSON export."""
    raise NotImplementedError


def parse_all(data_dir: Path) -> Iterator[RawRecord]:
    """Parse every supported broker file in a deterministic order."""
    raise NotImplementedError
