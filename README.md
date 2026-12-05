# Multi-Broker Trade Ledger

Merge three broker exports into a clean ledger, USD FIFO P&L, and anomaly report.

    python -m ledger --input data/ --output output/
    python -m pytest

Python 3.11+; runtime uses only the standard library. Install test deps with
`pip install -r requirements.txt`.

See `NOTES.md` for assumptions, trade-offs and next steps.
