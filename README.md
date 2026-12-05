# Multi-Broker Trade Ledger

Merge three broker exports into one clean ledger, USD FIFO P&L and anomaly report.

    python -m ledger --input data/ --output output/
    python -m pytest

Python 3.11+; runtime uses only the standard library. Test deps: `pip install -r requirements.txt`.
Outputs: `output/ledger.csv`, `output/pnl.csv`, `output/anomalies.csv`.
See `NOTES.md` for assumptions, trade-offs and next steps.
