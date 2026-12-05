# Multi-Broker Trade Ledger

Merge three broker exports into a clean ledger, USD FIFO P&L, and anomaly report.

    python -m ledger --input data/ --output output/
    python -m pytest

Python 3.11+. Runtime uses only the standard library; install test deps with
`pip install -r requirements.txt`.

Architecture: `ledger/` (cli, parsers, normalize, fx, pnl, writers), `data/`, `output/`.
