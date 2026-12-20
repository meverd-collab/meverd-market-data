# Market data

Store one CSV per Binance symbol and timeframe using this layout:

`{BINANCE_SYMBOL}/{TIMEFRAME}.csv`

Supported timeframes: `4h`, `8h`, `12h`, `1d`. Each file retains at most the latest 4,000 closed candles. Timestamps are UTC. Updates must be incremental and deduplicated by symbol, timeframe, and candle open time.

No market data or live collection workflow has been added yet.
