# Binance Spot candle synchronization

This repository includes a manually invoked, read-only market-data downloader. It does not place orders and has no scheduler or GitHub Actions workflow.

## Requirements

- Python 3.10+
- No third-party Python packages

## Watchlist format

Use a CSV or TSV file with exactly these required headers:

```csv
Symbol,Exchange
BTC,tabdil
ETH,kifpool
```

The source symbol and exchange label are matched exactly (case-insensitive) against the mapping file. Original watchlist values are never rewritten.

## Verified mapping format

Edit `mappings/binance_spot_symbols.json` and add rows under `symbols`:

```json
{
  "source_exchange": "tabdil",
  "source_symbol": "BTC",
  "binance_symbol": "BTCUSDT"
}
```

Only add a mapping after confirming that the Binance Spot symbol exists and is the intended asset. Ambiguous or unavailable symbols must remain unmapped.

## Manual execution

From the repository root:

```bash
python scripts/sync_market_data.py --watchlist watchlists/example.csv --timeframe 4h
```

Choose one timeframe per invocation: `4h`, `8h`, `12h`, or `1d`.

## Behavior

- Uses Binance Spot public REST endpoints only.
- Requests up to 1,000 klines per page.
- Initial population walks backward to collect up to 4,000 latest closed candles.
- Existing files are updated incrementally, starting at the latest stored candle so the most recent row can be refreshed.
- Incomplete candles are excluded using Binance server time.
- Rows are deduplicated by open time, sorted chronologically, and capped at 4,000.
- CSV paths are `market-data/{BINANCE_SYMBOL}/{TIMEFRAME}.csv`.
- Reports are written to `reports/update_status.json`.
- Network/API errors are retried with bounded backoff and recorded per symbol.

## Important boundaries

This script is not automatically executed. No GitHub Actions, cron schedule, or live collection has been enabled. A manual invocation will contact Binance and write candle CSVs and a report. Review the watchlist and verified mappings before running it.
