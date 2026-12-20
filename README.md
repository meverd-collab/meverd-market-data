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

## Manual candle synchronization

A manually invoked Binance Spot downloader is available at `scripts/sync_market_data.py`. Usage and mapping requirements are documented in `docs/binance-candle-sync.md`. The downloader validates each mapped symbol against Binance Spot market metadata, fetches up to 4,000 latest closed candles, updates existing files incrementally, and writes `reports/update_status.json`.

## Status

Repository foundation and manual downloader code are present. Source watchlists and verified symbol mappings are not yet populated. No live sync has been run, and no scheduled workflow or GitHub Actions workflow is enabled.
