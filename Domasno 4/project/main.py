
import os
import csv
import time
from datetime import datetime, timedelta, date
from typing import List, Dict, Optional

import requests

# =====================================================================
# Конфигурација
# =====================================================================

BASE_URL = "https://api.binance.com"
VS_SYMBOL_QUOTE = "USDT"       #(BTCUSDT, ETHUSDT, ...)
DATA_DIR = "../../data"
TOP_N_COINS = 1000
# Праг за ликвидност (во USDT) – можеш да го смениш
MIN_DAILY_VOLUME_USD = 10000

# =====================================================================
# Помошни функции
# =====================================================================

def ensure_data_dir() -> None:
    """creates data/ """
    os.makedirs(DATA_DIR, exist_ok=True)


def symbol_to_filename(symbol: str) -> str:
    """Име на CSV датотека за даден симбол."""
    safe_symbol = symbol.lower().replace("/", "_")
    return os.path.join(DATA_DIR, f"{safe_symbol}.csv")


def read_last_date_from_csv(symbol: str) -> Optional[date]:
    """
    Го чита последниот датум од CSV датотеката за даден симбол.
    Ако нема датотека или е празна, враќа None.
    """
    filename = symbol_to_filename(symbol)
    if not os.path.exists(filename):
        return None

    with open(filename, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        if not rows:
            return None
        last_row = rows[-1]
        try:
            return datetime.strptime(last_row["date"], "%Y-%m-%d").date()
        except Exception:
            return None


def append_rows_to_csv(symbol: str, rows: List[Dict]) -> None:
    """
    Додава редови во CSV датотеката за даден симбол.
    Ако датотеката не постои, пишува header.
    """
    filename = symbol_to_filename(symbol)
    file_exists = os.path.exists(filename)

    fieldnames = [
        "date",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "market_cap",   #quoteVolume (USDT)
    ]

    with open(filename, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        writer.writerows(rows)


def ms_to_date(ms: int) -> date:

    return datetime.utcfromtimestamp(ms / 1000).date()


def date_to_ms(d: date) -> int:

    dt = datetime(d.year, d.month, d.day)
    return int(dt.timestamp() * 1000)


# =====================================================================
# Филтер 1: Преземање листа на топ активни криптовалути (Binance)
# =====================================================================

def filter_1_fetch_top_coins() -> List[Dict]:
    """
    Ја презема листата на USDT парови од Binance и ги сортира по дневен промет (quoteVolume).
    Го користи endpoint-от /api/v3/ticker/24hr.
    """
    print("[Филтер 1] Преземам листа на топ криптовалути (Binance)...")

    url = f"{BASE_URL}/api/v3/ticker/24hr"
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    coins: List[Dict] = []

    for item in data:
        symbol = item["symbol"]

        # ако сакаме само USDT парови (BTCUSDT, ETHUSDT, ...)
        if not symbol.endswith(VS_SYMBOL_QUOTE):
            continue

        quote_volume = float(item.get("quoteVolume", "0"))

        # филтер по ликвидност
        if quote_volume < MIN_DAILY_VOLUME_USD:
            continue

        coins.append({
            "id": symbol,
            "symbol": symbol,
            "quote_volume": quote_volume
        })

    # сорт опаѓачки по промет
    coins.sort(key=lambda c: c["quote_volume"], reverse=True)

    top = coins[:TOP_N_COINS]
    print(f"[Филтер 1] Вкупно валидни: {len(top)}")
    return top


# =====================================================================
# Филтер 2: Проверка на последен датум на податоци во CSV
# =====================================================================

def filter_2_prepare_requests(coins: List[Dict]) -> List[Dict]:
    """
    За секој симбол се проверува до кој датум има податоци во CSV.
    Ако нема податоци, бараме ~10 години наназад.
    Ако има, бараме од следниот ден до денес.

    Враќа листа од „барања“ (tasks) за филтер 3:
        { "id": coin_id, "symbol": symbol, "from": date, "to": date }
    """
    print("[Филтер 2] Го проверуваме последниот датум на податоци...")
    today = datetime.today().date()
    ten_years_ago = today - timedelta(days=365 * 10)

    tasks = []
    for coin in coins:
        coin_id = coin["id"]
        symbol = coin["symbol"]

        last_date = read_last_date_from_csv(symbol)
        if last_date is None:
            start_date = ten_years_ago
        else:
            start_date = last_date + timedelta(days=1)

        if start_date > today:
            # Нема што да се пополнува
            continue

        task = {
            "id": coin_id,
            "symbol": symbol,
            "from": start_date,
            "to": today
        }
        tasks.append(task)
        print(f"  - {symbol}: од {start_date} до {today}")

    print(f"[Филтер 2] Подготвени {len(tasks)} барања за преземање податоци.")
    return tasks


# =====================================================================
# Помошна функција за Binance klines
# =====================================================================

def fetch_klines_for_range(symbol: str, date_from: date, date_to: date) -> List[Dict]:
    """
    Ги презема дневните (1d) klines за даден симбол и период,
    и ги враќа како листа од редови за CSV.
    """
    interval_ms = 24 * 60 * 60 * 1000  # 1 ден во милисекунди
    start_ms = date_to_ms(date_from)
    end_ms = date_to_ms(date_to + timedelta(days=1)) - 1

    all_rows: List[Dict] = []

    while start_ms <= end_ms:
        url = f"{BASE_URL}/api/v3/klines"
        params = {
            "symbol": symbol,
            "interval": "1d",
            "startTime": start_ms,
            "endTime": end_ms,
            "limit": 1000  # максимум по барање
        }

        resp = requests.get(url, params=params, timeout=15)
        if resp.status_code != 200:
            print(f"    ! Грешка {resp.status_code} за {symbol} при klines, прекинувам.")
            break

        klines = resp.json()
        if not klines:
            break

        for k in klines:
            open_time = int(k[0])
            d = ms_to_date(open_time)

            if d < date_from or d > date_to:
                continue

            open_price = float(k[1])
            high = float(k[2])
            low = float(k[3])
            close = float(k[4])
            volume = float(k[5])
            quote_volume = float(k[7])

            all_rows.append({
                "date": d.strftime("%Y-%m-%d"),
                "open": f"{open_price:.8f}",
                "high": f"{high:.8f}",
                "low": f"{low:.8f}",
                "close": f"{close:.8f}",
                "volume": f"{volume:.4f}",
                # Binance нема директен market cap → тука чуваме quoteVolume
                "market_cap": f"{quote_volume:.4f}",
            })

        # подготвува следен прозорец од 1000 денови
        last_open_time = int(klines[-1][0])
        next_open = last_open_time + interval_ms
        if next_open <= start_ms:
            break
        start_ms = next_open

    # сортира по датум
    all_rows.sort(key=lambda r: r["date"])
    return all_rows


# =====================================================================
# Филтер 3: Преземање и пополнување на недостасувачки податоци
# =====================================================================

def filter_3_fetch_and_store(tasks: List[Dict], sleep_between: float = 1.0) -> None:
    """
    За секое барање:
        - повикува Binance /api/v3/klines
        - ги претвора во OHLCV редови
        - ги запишува во CSV (append)
    """
    print("[Филтер 3] Преземаме OHLCV податоци од Binance и ги складираме во CSV...")
    ensure_data_dir()

    for i, task in enumerate(tasks, start=1):
        symbol = task["symbol"]
        date_from: date = task["from"]
        date_to: date = task["to"]

        print(f"  [{i}/{len(tasks)}] {symbol}: барам податоци ({date_from} - {date_to})...")

        try:
            rows = fetch_klines_for_range(symbol, date_from, date_to)
        except Exception as e:
            print(f"    ! Исклучок за {symbol}: {e}")
            time.sleep(sleep_between)
            continue

        if rows:
            append_rows_to_csv(symbol, rows)
            print(f"    + Додадени {len(rows)} редови за {symbol}")
        else:
            print(f"    - Нема нови податоци за {symbol}")

        # мал sleep за да не го спамираме API-то
        time.sleep(sleep_between)

    print("[Филтер 3] Завршено со пополнување на податоците.")


# =====================================================================
# PIPELINE + тајмер
# =====================================================================

def run_pipeline():
    """
    Главна цевка (pipe):

        Филтер 1 -> Филтер 2 -> Филтер 3
    """
    start_time = time.perf_counter()

    # Филтер 1: преземи топ монети од Binance
    coins = filter_1_fetch_top_coins()

    # Филтер 2: провери последен датум и подготви задачи
    tasks = filter_2_prepare_requests(coins)

    tasks = tasks[:1000]

    # Филтер 3: преземи и зачувај недостасувачки податоци
    filter_3_fetch_and_store(tasks, sleep_between=0.01)



    end_time = time.perf_counter()
    elapsed = end_time - start_time

    print("\n===========================================")
    print(f"PIPELINE заврши за {elapsed:.2f} секунди.")
    print("===========================================")


if __name__ == "__main__":
    run_pipeline()
