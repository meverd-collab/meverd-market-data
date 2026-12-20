#!/usr/bin/env python3
"""Incremental Binance Spot OHLCV downloader for MEVERD Market Data.

No scheduler or GitHub Actions integration is included. This script only runs
when invoked manually by the operator.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "https://api.binance.com"
LIMIT = 1000
MAX_CANDLES = 4000
TIMEFRAMES = {"4h", "8h", "12h", "1d"}
FIELDS = [
    "symbol", "timeframe", "open_time", "open", "high", "low",
    "close", "volume", "close_time",
]
class BinanceError(RuntimeError):
    pass


def utc_iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


def parse_utc(value: str) -> int:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError(f"Timestamp must include timezone: {value}")
    return int(parsed.timestamp() * 1000)


def request_json(path: str, params: dict[str, Any] | None = None) -> Any:
    url = f"{BASE_URL}{path}"
    if params:
        url += "?" + urlencode(params)
    for attempt in range(5):
        request = Request(url, headers={"User-Agent": "MEVERD-Market-Data/1.0"})
        try:
            with urlopen(request, timeout=20) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            if exc.code in (418, 429, 500, 502, 503, 504) and attempt < 4:
                retry_after = exc.headers.get("Retry-After")
                delay = int(retry_after) if retry_after and retry_after.isdigit() else 2 ** attempt
                time.sleep(min(delay, 30))
                continue
            raise BinanceError(f"Binance HTTP {exc.code}: {body[:500]}") from exc
        except (URLError, TimeoutError) as exc:
            if attempt < 4:
                time.sleep(2 ** attempt)
                continue
            raise BinanceError(f"Binance network error: {exc}") from exc
    raise BinanceError("Binance request failed after retries")


def server_time_ms() -> int:
    payload = request_json("/api/v3/time")
    return int(payload["serverTime"])


def validate_spot_symbol(symbol: str) -> None:
    payload = request_json("/api/v3/exchangeInfo", {"symbol": symbol})
    symbols = payload.get("symbols", []) if isinstance(payload, dict) else []
    if len(symbols) != 1 or symbols[0].get("symbol") != symbol:
        raise BinanceError(f"{symbol} is not a recognized Binance Spot symbol")
    market = symbols[0]
    if market.get("status") != "TRADING" or market.get("isSpotTradingAllowed") is False:
        raise BinanceError(f"{symbol} is not currently enabled for Binance Spot trading")


def fetch_klines(symbol: str, interval: str, **params: Any) -> list[list[Any]]:
    query = {"symbol": symbol, "interval": interval, "limit": LIMIT, **params}
    payload = request_json("/api/v3/klines", query)
    if not isinstance(payload, list):
        raise BinanceError(f"Unexpected kline response for {symbol} {interval}")
    return payload


def load_mapping(path: Path) -> dict[tuple[str, str], str]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload.get("symbols", [])
    result: dict[tuple[str, str], str] = {}
    for row in rows:
        key = (str(row["source_exchange"]).strip().casefold(),
               str(row["source_symbol"]).strip().casefold())
        target = str(row["binance_symbol"]).strip().upper()
        if not target:
            continue
        if key in result and result[key] != target:
            raise ValueError(f"Conflicting Binance mappings for {key}")
        result[key] = target
    return result


def read_watchlist(path: Path) -> list[dict[str, str]]:
    text = path.read_text(encoding="utf-8-sig")
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;")
    except csv.Error:
        dialect = csv.excel_tab if "\t" in sample else csv.excel
    reader = csv.DictReader(text.splitlines(), dialect=dialect)
    if not reader.fieldnames or not {"Symbol", "Exchange"}.issubset(set(reader.fieldnames)):
        raise ValueError("Watchlist must have headers: Symbol,Exchange")
    rows = []
    for row in reader:
        symbol = (row.get("Symbol") or "").strip()
        exchange = (row.get("Exchange") or "").strip()
        if symbol and exchange:
            rows.append({"Symbol": symbol, "Exchange": exchange})
    return rows


def candle_from_api(symbol: str, timeframe: str, row: list[Any]) -> dict[str, str]:
    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "open_time": utc_iso(int(row[0])),
        "open": str(row[1]),
        "high": str(row[2]),
        "low": str(row[3]),
        "close": str(row[4]),
        "volume": str(row[5]),
        "close_time": utc_iso(int(row[6])),
    }


def read_existing(path: Path, symbol: str, timeframe: str) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != FIELDS:
            raise ValueError(f"Unexpected CSV columns in {path}")
        rows = []
        for row in reader:
            if row.get("symbol") != symbol or row.get("timeframe") != timeframe:
                raise ValueError(f"Symbol/timeframe mismatch inside {path}")
            rows.append({field: row[field] for field in FIELDS})
        return rows


def fetch_initial(symbol: str, timeframe: str, now_ms: int) -> list[dict[str, str]]:
    collected: dict[int, dict[str, str]] = {}
    end_time = now_ms
    for _ in range((MAX_CANDLES + LIMIT) // LIMIT):
        page = fetch_klines(symbol, timeframe, endTime=end_time)
        if not page:
            break
        for item in page:
            candle = candle_from_api(symbol, timeframe, item)
            if parse_utc(candle["close_time"]) < now_ms:
                collected[int(item[0])] = candle
        oldest_open = int(page[0][0])
        if oldest_open <= 0 or len(page) < LIMIT:
            break
        end_time = oldest_open - 1
        time.sleep(0.15)
    return [collected[key] for key in sorted(collected)][-MAX_CANDLES:]


def fetch_incremental(
    symbol: str, timeframe: str, last_open_ms: int, now_ms: int
) -> list[dict[str, str]]:
    collected: dict[int, dict[str, str]] = {}
    start_time = last_open_ms
    while start_time < now_ms:
        page = fetch_klines(symbol, timeframe, startTime=start_time)
        if not page:
            break
        for item in page:
            candle = candle_from_api(symbol, timeframe, item)
            if parse_utc(candle["close_time"]) < now_ms:
                collected[int(item[0])] = candle
        newest_open = int(page[-1][0])
        next_start = newest_open + 1
        if next_start <= start_time or len(page) < LIMIT:
            break
        start_time = next_start
        time.sleep(0.15)
    return [collected[key] for key in sorted(collected)]


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def validate_candles(rows: list[dict[str, str]]) -> None:
    previous = None
    for row in rows:
        key = parse_utc(row["open_time"])
        if previous is not None and key <= previous:
            raise ValueError("Candle open times are not strictly increasing")
        previous = key
        values = [Decimal(row[name]) for name in ("open", "high", "low", "close", "volume")]
        if any(not value.is_finite() or value < 0 for value in values):
            raise ValueError("Candle contains a negative or non-finite numeric value")
        if values[1] < max(values[0], values[2], values[3]):
            raise ValueError("Candle high is inconsistent")
        if values[2] > min(values[0], values[1], values[3]):
            raise ValueError("Candle low is inconsistent")


def sync_one(
    source_symbol: str, source_exchange: str, binance_symbol: str,
    timeframe: str, now_ms: int,
) -> dict[str, Any]:
    validate_spot_symbol(binance_symbol)
    path = ROOT / "market-data" / binance_symbol / f"{timeframe}.csv"
    existing = read_existing(path, binance_symbol, timeframe)
    if existing:
        last_open_ms = parse_utc(existing[-1]["open_time"])
        fetched = fetch_incremental(binance_symbol, timeframe, last_open_ms, now_ms)
        mode = "incremental"
    else:
        fetched = fetch_initial(binance_symbol, timeframe, now_ms)
        mode = "initial"
    merged = {parse_utc(row["open_time"]): row for row in existing}
    for row in fetched:
        merged[parse_utc(row["open_time"])] = row
    final_rows = [merged[key] for key in sorted(merged)][-MAX_CANDLES:]
    validate_candles(final_rows)
    if final_rows:
        write_csv(path, final_rows)
    return {
        "source_symbol": source_symbol,
        "source_exchange": source_exchange,
        "binance_symbol": binance_symbol,
        "timeframe": timeframe,
        "mode": mode,
        "fetched_closed_candles": len(fetched),
        "stored_candles": len(final_rows),
        "file": str(path.relative_to(ROOT)),
        "status": "updated" if fetched else ("unchanged" if existing else "empty"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync closed Binance Spot candles.")
    parser.add_argument("--watchlist", required=True, help="CSV/TSV with Symbol,Exchange headers")
    parser.add_argument("--timeframe", required=True, choices=sorted(TIMEFRAMES))
    parser.add_argument("--mapping", default="mappings/binance_spot_symbols.json")
    args = parser.parse_args()

    watchlist_path = Path(args.watchlist)
    if not watchlist_path.is_absolute():
        watchlist_path = ROOT / watchlist_path
    mapping_path = Path(args.mapping)
    if not mapping_path.is_absolute():
        mapping_path = ROOT / mapping_path

    report: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "Binance Spot",
        "timeframe": args.timeframe,
        "watchlist": str(watchlist_path.relative_to(ROOT)) if watchlist_path.is_relative_to(ROOT) else str(watchlist_path),
        "results": [],
        "summary": {},
    }
    try:
        watchlist = read_watchlist(watchlist_path)
        mappings = load_mapping(mapping_path)
        now_ms = server_time_ms()
    except (OSError, ValueError, KeyError, json.JSONDecodeError, BinanceError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    for item in watchlist:
        key = (item["Exchange"].casefold(), item["Symbol"].casefold())
        target = mappings.get(key)
        if not target:
            report["results"].append({
                "source_symbol": item["Symbol"],
                "source_exchange": item["Exchange"],
                "status": "unmapped",
                "error": "No exact verified mapping in mapping file",
            })
            continue
        try:
            report["results"].append(sync_one(
                item["Symbol"], item["Exchange"], target, args.timeframe, now_ms
            ))
        except (OSError, ValueError, KeyError, InvalidOperation, BinanceError) as exc:
            report["results"].append({
                "source_symbol": item["Symbol"],
                "source_exchange": item["Exchange"],
                "binance_symbol": target,
                "timeframe": args.timeframe,
                "status": "error",
                "error": str(exc),
            })

    statuses = [row["status"] for row in report["results"]]
    report["summary"] = {
        "watchlist_rows": len(watchlist),
        "updated": statuses.count("updated"),
        "unchanged": statuses.count("unchanged"),
        "unmapped": statuses.count("unmapped"),
        "empty": statuses.count("empty"),
        "errors": statuses.count("error"),
    }
    report_path = ROOT / "reports" / "update_status.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    return 1 if report["summary"]["errors"] or report["summary"]["unmapped"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
