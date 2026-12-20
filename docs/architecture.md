# Repository architecture

1. Read the selected source watchlist from `watchlists/`.
2. Resolve source symbols against the verified Binance Spot mapping in `mappings/` without changing the source watchlist.
3. For the selected timeframe, fetch only closed Binance Spot candles.
4. Initialize a missing symbol/timeframe file with paginated history, then update existing files incrementally.
5. Deduplicate by `(symbol, timeframe, open_time)`, sort chronologically, and retain the latest 4,000 closed candles.
6. Write a status report that records matched, unmatched, updated, unchanged, and failed symbols.
7. Commit updates in batches.

A scanner consumes the chosen watchlist and timeframe; it does not own or duplicate the central candle store. Strategy and signal logic remain in scanner repositories.

## Operational boundary

This repository foundation does not enable scheduled jobs, live collection, or trading. Those require a separately reviewed implementation and explicit user approval. Repository history cleanup or rewriting requires a verified backup and explicit approval.
