from datetime import datetime, timedelta, date
import requests

from market.models import Candle, MarketSymbol

BASE_URL = "https://api.binance.com"
VS_SYMBOL_QUOTE = "USDT"
MIN_DAILY_VOLUME_USD = 10000


def fetch_top_usdt_symbols(limit=20):
    data = requests.get(f"{BASE_URL}/api/v3/ticker/24hr", timeout=15).json()

    coins = []
    for item in data:
        symbol = item["symbol"]
        if not symbol.endswith(VS_SYMBOL_QUOTE):
            continue

        qv = float(item.get("quoteVolume", "0") or 0)
        if qv < MIN_DAILY_VOLUME_USD:
            continue

        coins.append((symbol, qv))

    coins.sort(key=lambda x: x[1], reverse=True)
    top = coins[:limit]

    # запиши/апдејтирај листа на симболи во база
    symbols = []
    for sym, qv in top:
        MarketSymbol.objects.update_or_create(
            symbol=sym,
            defaults={"quote_volume": qv}
        )
        symbols.append(sym)

    return symbols


def get_last_date(symbol: str):
    last = Candle.objects.filter(symbol=symbol).order_by("-date").first()
    return last.date if last else None


def fetch_klines_all(symbol: str, start_d, end_d):
    all_klines = []
    start_ms = int(datetime(start_d.year, start_d.month, start_d.day).timestamp() * 1000)
    end_ms = int(datetime(end_d.year, end_d.month, end_d.day).timestamp() * 1000)

    while True:
        params = {
            "symbol": symbol,
            "interval": "1d",
            "startTime": start_ms,
            "endTime": end_ms,
            "limit": 1000
        }

        resp = requests.get(f"{BASE_URL}/api/v3/klines", params=params, timeout=15)
        resp.raise_for_status()
        batch = resp.json()

        if not batch:
            break

        all_klines.extend(batch)

        # move start to next candle after last open time
        last_open_time = batch[-1][0]
        next_open_time = last_open_time + 24 * 60 * 60 * 1000
        if next_open_time > end_ms:
            break

        start_ms = next_open_time

        # safety: ако batch помал од 1000, значи сме стигнале до крај
        if len(batch) < 1000:
            break

    return all_klines


def upsert_candles(symbol: str, klines):
    for k in klines:
        d = datetime.utcfromtimestamp(k[0] / 1000).date()
        Candle.objects.update_or_create(
            symbol=symbol,
            date=d,
            defaults={
                "open": float(k[1]),
                "high": float(k[2]),
                "low": float(k[3]),
                "close": float(k[4]),
                "volume": float(k[5]),
                "quote_volume": float(k[7]),
            }
        )


def run_pipeline(limit_symbols=20):
    today = datetime.utcnow().date()
    ten_years_ago = today - timedelta(days=365 * 10)

    symbols = fetch_top_usdt_symbols(limit=limit_symbols)

    for sym in symbols:
        last = get_last_date(sym)
        start = ten_years_ago if last is None else (last + timedelta(days=1))
        if start > today:
            continue

        klines = fetch_klines_all(sym, start, today)
        if isinstance(klines, list) and klines:
            upsert_candles(sym, klines)