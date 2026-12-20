# Binance Spot symbol mapping file

The JSON mapping file is intentionally empty until source watchlists are checked against Binance Spot market metadata. Do not guess mappings, particularly for annotated or ambiguous source symbols.

Each entry requires:
- `source_exchange`: exact source exchange label as shown in the watchlist
- `source_symbol`: original symbol as shown in the watchlist
- `binance_symbol`: verified Binance Spot trading symbol (for example, a confirmed USDT pair)

Matching is case-insensitive but otherwise exact. Keep original labels in the watchlist.
