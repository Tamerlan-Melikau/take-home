# Notes

## Assumptions

- `executed_at_utc` is written as `YYYY-MM-DDTHH:MM:SSZ`; date-only exports are treated as `00:00:00Z`. The task text shows both forms, so I chose one consistent UTC representation.
- Broker A currency is always USD. Missing fees are treated as zero.
- Ticker suffixes are stripped only for a known exchange list (`US`, `NL`, `DE`, ...); a real class suffix such as `BRK.B` is preserved.
- The duplicate window is inclusive: the same broker, ticker, side, quantity and price within `<= 1s` of any kept row is a duplicate. The first occurrence wins.
- Validation order is: date -> ticker -> side -> numeric fields -> quantity -> price -> currency. The first failure becomes the single anomaly reason.
- Duplicates and oversells are handled after validation. Oversells stay in the ledger, contribute matched quantity to P&L, and leave `open_quantity` non-negative.
- All fees for a ticker are subtracted from realized P&L, including open positions and unmatched sell quantities, as the task states.
- FX uses Frankfurter `base=USD`; returned rates are units per USD, so they are inverted to USD per one unit of trade currency. The latest earlier ECB date is used for weekends and holidays.
- FX is prefetched once per run over `min(trade date) - 7 days .. max(trade date)`. USD uses rate 1 and the trade date.
- Rounding is done only when writing: `fx_rate` 6 decimals, `price_usd`/`fee_usd` 4, P&L/fees 2, `ROUND_HALF_UP`.
- `source_row` is the physical CSV line (header = 1, blank lines count) and the 1-based fill index across all orders for JSON.
- JSON `raw` is a compact JSON object with order context plus the original fill.
- The ledger is sorted by `(executed_at_utc, trade_id)` with plain string comparison for `trade_id`; P&L by ticker; anomalies by source file and row.
- Input files are read as `utf-8-sig` to handle the broker A BOM; output CSV is UTF-8 without BOM.

## Trade-offs

- Whole files are loaded into memory. That is fine for the provided 3 KB exports; large files would need streaming or SQLite.
- Duplicate detection compares each trade against all kept trades (O(n^2)). With 172 source rows this is trivial, but an index keyed by `(broker, ticker, side, quantity, price)` would scale better.
- FX is fetched once with no on-disk cache or retry loop. A failed API call fails the run; a production version would add retries, backoff and a cache.
- The pipeline assigns one anomaly reason per row, as the output schema requires. A row with several independent problems reports the first one in the validation order.
- There is no progress logging; the CLI prints only errors.

## Verification

- 159 ledger rows, 14 anomalies, 10 P&L rows on the provided data.
- 34 tests pass.
- Holiday FX fallback checked: 06.04 uses the 02.04 rate; the `+02:00` fill is converted to UTC before selecting the FX date.

## What I'd do next

- Add FX retries/backoff and a local cache so repeated runs do not hit the API.
- Add tests for quoted CSV fields, CRLF, malformed JSON, missing files and the exact duplicate/oversell boundaries.
- Add property-based tests for FIFO invariants (open quantity never negative, P&L reconciliation).
- Stream large inputs instead of loading everything into memory, and benchmark with synthetic data.
- Add a small CI workflow (`pytest`) and a lint/type-check step.
- Expose `--verbose` and `--fx-cache` options if the tool grows beyond the take-home scope.

## Time spent

About 2.5 hours, including data inspection, implementation, manual verification against the provided exports and the FX API, and the tests.
