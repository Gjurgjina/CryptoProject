import requests
import pandas as pd
import numpy as np

from ta.momentum import RSIIndicator, StochasticOscillator
from ta.trend import MACD, ADXIndicator, CCIIndicator, SMAIndicator, EMAIndicator, WMAIndicator
from ta.volatility import BollingerBands

DJANGO_CANDLES_API = "http://web:8000/api/candles/{symbol}/?days={days}"


def _signal_from_counts(buy: int, sell: int) -> str:
    if buy > sell + 1:
        return "BUY"
    if sell > buy + 1:
        return "SELL"
    return "HOLD"


def _clean_df(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.replace([np.inf, -np.inf], np.nan, inplace=True)
    df.dropna(inplace=True)
    return df


def _calc_signals_for_frame(df: pd.DataFrame) -> dict:
    out = {"indicators": {}, "signal": "HOLD", "buy_votes": 0, "sell_votes": 0}

    if df is None or len(df) < 60:
        out["error"] = "Not enough data"
        return out

    close = df["close"]
    high = df["high"]
    low = df["low"]
    vol = df["volume"]

    buy = sell = 0

    # 1) RSI
    rsi = RSIIndicator(close, 14).rsi().iloc[-1]
    out["indicators"]["RSI(14)"] = round(float(rsi), 2)
    if rsi < 30:
        buy += 1
    elif rsi > 70:
        sell += 1

    # 2) MACD
    macd = MACD(close)
    m, s, h = macd.macd().iloc[-1], macd.macd_signal().iloc[-1], macd.macd_diff().iloc[-1]
    out["indicators"]["MACD"] = round(float(m), 4)
    out["indicators"]["MACD_signal"] = round(float(s), 4)
    out["indicators"]["MACD_hist"] = round(float(h), 4)
    if m > s and h > 0:
        buy += 1
    elif m < s and h < 0:
        sell += 1

    # 3) Stochastic
    stoch = StochasticOscillator(high, low, close)
    k, d = stoch.stoch().iloc[-1], stoch.stoch_signal().iloc[-1]
    out["indicators"]["Stoch %K"] = round(float(k), 2)
    out["indicators"]["Stoch %D"] = round(float(d), 2)
    if k < 20 and k > d:
        buy += 1
    elif k > 80 and k < d:
        sell += 1

    # 4) ADX
    adx = ADXIndicator(high, low, close).adx().iloc[-1]
    out["indicators"]["ADX(14)"] = round(float(adx), 2)

    # 5) CCI
    cci = CCIIndicator(high, low, close).cci().iloc[-1]
    out["indicators"]["CCI(20)"] = round(float(cci), 2)
    if cci < -100:
        buy += 1
    elif cci > 100:
        sell += 1

    # 6) SMA
    sma20, sma50 = SMAIndicator(close, 20).sma_indicator().iloc[-1], SMAIndicator(close, 50).sma_indicator().iloc[-1]
    out["indicators"]["SMA20"] = round(float(sma20), 4)
    out["indicators"]["SMA50"] = round(float(sma50), 4)
    if sma20 > sma50:
        buy += 1
    elif sma20 < sma50:
        sell += 1

    # 7) EMA
    ema20, ema50 = EMAIndicator(close, 20).ema_indicator().iloc[-1], EMAIndicator(close, 50).ema_indicator().iloc[-1]
    out["indicators"]["EMA20"] = round(float(ema20), 4)
    out["indicators"]["EMA50"] = round(float(ema50), 4)
    if ema20 > ema50:
        buy += 1
    elif ema20 < ema50:
        sell += 1

    # 8) WMA
    wma20, wma50 = WMAIndicator(close, 20).wma().iloc[-1], WMAIndicator(close, 50).wma().iloc[-1]
    out["indicators"]["WMA20"] = round(float(wma20), 4)
    out["indicators"]["WMA50"] = round(float(wma50), 4)
    if wma20 > wma50:
        buy += 1
    elif wma20 < wma50:
        sell += 1

    # 9) Bollinger Bands
    bb = BollingerBands(close)
    upper, lower = bb.bollinger_hband().iloc[-1], bb.bollinger_lband().iloc[-1]
    last = close.iloc[-1]
    out["indicators"]["BB_upper"] = round(float(upper), 4)
    out["indicators"]["BB_lower"] = round(float(lower), 4)
    if last < lower:
        buy += 1
    elif last > upper:
        sell += 1

    # 10) Volume SMA
    v_sma = vol.rolling(20).mean().iloc[-1]
    out["indicators"]["Vol_SMA20"] = round(float(v_sma), 4)
    if vol.iloc[-1] > v_sma * 1.2:
        out["indicators"]["Volume_signal"] = "High"
    else:
        out["indicators"]["Volume_signal"] = "Normal"

    out["buy_votes"] = buy
    out["sell_votes"] = sell
    out["signal"] = _signal_from_counts(buy, sell)

    return out


def _series_to_list(series, decimals):
    return [round(float(x), decimals) if pd.notna(x) else None for x in series]


def _build_chart_payload(df: pd.DataFrame, max_points: int):
    if len(df) < 60:
        return {"error": "Not enough points"}

    df = df.tail(max_points)
    close = df["close"]

    return {
        "labels": [d.strftime("%Y-%m-%d") for d in df.index],
        "close": _series_to_list(close, 4),
        "sma20": _series_to_list(SMAIndicator(close, 20).sma_indicator(), 4),
        "ema20": _series_to_list(EMAIndicator(close, 20).ema_indicator(), 4),
        "rsi": _series_to_list(RSIIndicator(close).rsi(), 2),
    }


def build_technical_analysis(symbol: str, days: int = 2000) -> dict:
    try:
        url = DJANGO_CANDLES_API.format(symbol=symbol.upper(), days=days)
        data = requests.get(url, timeout=10).json()["candles"]
    except Exception as e:
        return {"symbol": symbol, "error": f"API error: {str(e)}"}

    df = pd.DataFrame(data)
    df["date"] = pd.to_datetime(df["date"])
    df = _clean_df(df.set_index("date"))

    return {
        "symbol": symbol.upper(),
        "daily": _calc_signals_for_frame(df),
        "weekly": _calc_signals_for_frame(df.resample("W").mean()),
        "monthly": _calc_signals_for_frame(df.resample("M").mean()),
        "charts": {
            "daily": _build_chart_payload(df, 220),
            "weekly": _build_chart_payload(df.resample("W").mean(), 180),
            "monthly": _build_chart_payload(df.resample("M").mean(), 120),
        }
    }
