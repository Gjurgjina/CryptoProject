# technical_analysis.py

import os
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd

from ta.momentum import RSIIndicator, StochasticOscillator
from ta.trend import MACD, ADXIndicator, SMAIndicator, EMAIndicator, CCIIndicator
from ta.volatility import BollingerBands

# ги земаме патеките/функциите од main.py
from main import symbol_to_filename, DATA_DIR as RAW_DATA_DIR


# =====================================================================
# Конфигурација
# =====================================================================

DATA_DIR = Path(RAW_DATA_DIR)     # истата "data/" што ја користи main.py
OUTPUT_DIR = Path("ta_data")      # тука ќе ги снимаме резултатите
OUTPUT_DIR.mkdir(exist_ok=True)


# =====================================================================
# Вчитување на податоци
# =====================================================================

def load_ohlcv(symbol: str) -> pd.DataFrame:
    """
    Вчитува OHLCV податоци за даден симбол користејќи го истото
    правило за име на фајл како main.py.
    """
    file_path = Path(symbol_to_filename(symbol))

    if not file_path.exists():
        raise FileNotFoundError(f"Не постои CSV за {symbol}: {file_path}")

    df = pd.read_csv(file_path)

    if "date" not in df.columns:
        raise ValueError("Во CSV мора да има колона 'date'")

    df["date"] = pd.to_datetime(df["date"])
    df.set_index("date", inplace=True)

    # се уверуваме дека бројчаните колони се float
    for col in ["open", "high", "low", "close", "volume"]:
        if col not in df.columns:
            raise ValueError(f"Недостасува колона '{col}' во CSV за {symbol}")
        df[col] = df[col].astype(float)

    return df


# =====================================================================
# Пресемплирање: дневно / неделно / месечно
# =====================================================================

def to_weekly(df: pd.DataFrame) -> pd.DataFrame:
    """Дневни во неделни (7D)."""
    weekly = df.resample("7D").agg({
        "open": "first",
        "high": "max",
        "low": "min",
        "close": "last",
        "volume": "sum",
    }).dropna()
    return weekly


def to_monthly(df: pd.DataFrame) -> pd.DataFrame:
    """Дневни во месечни."""
    monthly = df.resample("M").agg({
        "open": "first",
        "high": "max",
        "low": "min",
        "close": "last",
        "volume": "sum",
    }).dropna()
    return monthly


# =====================================================================
# Технички индикатори (10 вкупно)
# =====================================================================

def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Додава 10 технички индикатори:

    Осцилатори (5):
        - RSI(14)
        - MACD(12,26,9)
        - Stochastic (K/D)
        - ADX(14)
        - CCI(20)

    Moving averages (5):
        - SMA(20)
        - EMA(20)
        - WMA(20)
        - Bollinger Bands(20, 2σ)  -> mid/upper/lower
        - Volume MA(20)
    """

    df = df.copy()

    close = df["close"]
    high = df["high"]
    low = df["low"]
    volume = df["volume"]

    # 1) RSI
    rsi = RSIIndicator(close=close, window=14)
    df["rsi_14"] = rsi.rsi()

    # 2) MACD (12,26,9)
    macd = MACD(close=close)  # default e 12,26,9
    df["macd"] = macd.macd()
    df["macd_signal"] = macd.macd_signal()
    df["macd_hist"] = macd.macd_diff()

    # 3) Stochastic
    stoch = StochasticOscillator(high=high, low=low, close=close)
    df["stoch_k"] = stoch.stoch()
    df["stoch_d"] = stoch.stoch_signal()

    # 4) ADX
    adx = ADXIndicator(high=high, low=low, close=close, window=14)
    df["adx_14"] = adx.adx()

    # 5) CCI
    cci = CCIIndicator(high=high, low=low, close=close, window=20)
    df["cci_20"] = cci.cci()

    # 6) SMA 20
    sma = SMAIndicator(close=close, window=20)
    df["sma_20"] = sma.sma_indicator()

    # 7) EMA 20
    ema = EMAIndicator(close=close, window=20)
    df["ema_20"] = ema.ema_indicator()

    # 8) WMA 20 (рачно)
    weights = np.arange(1, 21)
    df["wma_20"] = close.rolling(20).apply(
        lambda prices: np.dot(prices, weights) / weights.sum(),
        raw=True
    )

    # 9) Bollinger Bands 20
    bb = BollingerBands(close=close, window=20, window_dev=2)
    df["bb_mid"] = bb.bollinger_mavg()
    df["bb_upper"] = bb.bollinger_hband()
    df["bb_lower"] = bb.bollinger_lband()

    # 10) Volume MA 20
    df["vma_20"] = volume.rolling(20).mean()

    return df


# =====================================================================
# Buy / Sell / Hold сигнали
# =====================================================================

def generate_signals(df: pd.DataFrame) -> pd.DataFrame:
    """
    Едноставна стратегија:
      BUY  ако: close > ema_20, macd > macd_signal, rsi < 70
      SELL ако: close < ema_20, macd < macd_signal, rsi > 30
      инаку: HOLD
    """
    df = df.copy()

    buy_cond = (
        (df["close"] > df["ema_20"]) &
        (df["macd"] > df["macd_signal"]) &
        (df["rsi_14"] < 70)
    )

    sell_cond = (
        (df["close"] < df["ema_20"]) &
        (df["macd"] < df["macd_signal"]) &
        (df["rsi_14"] > 30)
    )

    df["signal"] = "HOLD"
    df.loc[buy_cond, "signal"] = "BUY"
    df.loc[sell_cond, "signal"] = "SELL"

    return df


# =====================================================================
# Главна анализа за еден симбол (3 timeframes)
# =====================================================================

def analyze_symbol(symbol: str) -> Dict[str, pd.DataFrame]:
    """
    Враќа DataFrame-и за:
      - daily
      - weekly
      - monthly
    Секој има индикатори + сигнал.
    """

    # Дневни
    df_daily = load_ohlcv(symbol)
    df_daily = add_indicators(df_daily)
    df_daily = generate_signals(df_daily)

    # Неделни
    df_weekly_base = to_weekly(df_daily)
    df_weekly = add_indicators(df_weekly_base)
    df_weekly = generate_signals(df_weekly)

    # Месечни
    df_monthly_base = to_monthly(df_daily)
    df_monthly = add_indicators(df_monthly_base)
    df_monthly = generate_signals(df_monthly)

    return {
        "daily": df_daily,
        "weekly": df_weekly,
        "monthly": df_monthly,
    }


def save_analysis(symbol: str) -> None:
    """
    Снима 3 CSV фајла:
      ta_data/<symbol>_daily_ta.csv
      ta_data/<symbol>_weekly_ta.csv
      ta_data/<symbol>_monthly_ta.csv
    """
    results = analyze_symbol(symbol)

    for tf_name, df in results.items():
        out_path = OUTPUT_DIR / f"{symbol.lower()}_{tf_name}_ta.csv"
        df.to_csv(out_path)
        print(f"[{symbol}] Saved {tf_name} analysis -> {out_path}")


# =====================================================================
# Помошна: кои симболи ги имаме во data/
# =====================================================================

def list_available_symbols() -> List[str]:
    symbols: List[str] = []
    if not DATA_DIR.exists():
        return symbols

    for fname in os.listdir(DATA_DIR):
        fname = fname.lower()
        if fname.endswith(".csv"):
            sym = fname.replace(".csv", "").upper()
            symbols.append(sym)

    return sorted(symbols)


# =====================================================================
# CLI – за да тестираме
# =====================================================================

if __name__ == "__main__":
    syms = list_available_symbols()
    if not syms:
        print("Нема CSV фајлови во data/. Прво пушти го main.py за да ги симнеш.")
    else:
        print("Ќе направам техничка анализа за:")
        print(", ".join(syms))
        for s in syms:
            save_analysis(s)
