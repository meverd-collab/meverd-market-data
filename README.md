# MEVERD Market Data

Central repository for MEVERD market-data inputs and read-only market data used by connected scanners.

## Scope

- Maintain independent source watchlists under `watchlists/`.
- Maintain Binance Spot symbol mappings under `mappings/`.
- Store closed-candle datasets by symbol and timeframe under `market-data/`.
- Keep scanner strategy and signal-generation logic in the scanner repositories.

## Data policy

- Source exchange and original symbol labels must be preserved in watchlists.
- Binance lookup normalization must not overwrite the original source symbol.
- Candle timestamps are UTC.
- Only closed candles are eligible for stored datasets.
- Each symbol/timeframe dataset is capped at the latest 4,000 candles.
- Candle identity is the combination of symbol, timeframe, and open time.
- Updates must be incremental, deduplicated, and committed in batches.

## Initial timeframes

- `4h`
- `8h`
- `12h`
- `1d`

A scan run should select one timeframe at a time.

## Safety and operations

No scheduled/live collection, external publication, or trading action is enabled by this repository's initial setup. Those operations require explicit approval.

Repository-size monitoring thresholds:
- 500 MB: warning
- 800 MB: critical warning; recommend reviewing storage and repository history

History rewriting or repository rebuilding requires a verified backup and explicit approval.

## Status

Foundation setup only. Watchlist contents, mappings, candle data, and automated update workflows are not yet populated or enabled.
