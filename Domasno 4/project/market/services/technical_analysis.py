import pandas as pd

from ta.momentum import RSIIndicator, StochasticOscillator
from ta.trend import MACD, ADXIndicator, CCIIndicator, SMAIndicator, EMAIndicator, WMAIndicator
from ta.volatility import BollingerBands
import numpy as np


from ..models import Candle


OSCILLATORS = ["RSI", "MACD", "STOCH", "ADX", "CCI"]
MOVING_AVGS = ["SMA", "EMA", "WMA", "BBANDS", "VOL_SMA"]


def _signal_from_counts(buy_count: int, sell_count: int) -> str:
    if buy_count > sell_count + 1:
        return "BUY"
    if sell_count > buy_count + 1:
        return "SELL"
    return "HOLD"


def _calc_signals_for_frame(df: pd.DataFrame) -> dict:
    """
    df columns: open, high, low, close, volume, quote_volume
    index: datetime (date)
    """
    out = {"indicators": {}, "signal": "HOLD"}

    if df is None or len(df) < 60:
        out["error"] = "Not enough data (need ~60+ rows for stable indicators)."
        return out

    close = df["close"]
    high = df["high"]
    low = df["low"]
    vol = df["volume"]

    buy = 0
    sell = 0

    # 1) RSI (oscillator)
    rsi = RSIIndicator(close=close, window=14).rsi()
    rsi_last = float(rsi.iloc[-1])
    out["indicators"]["RSI(14)"] = round(rsi_last, 2)
    if rsi_last < 30:
        buy += 1
        out["indicators"]["RSI_signal"] = "BUY (oversold)"
    elif rsi_last > 70:
        sell += 1
        out["indicators"]["RSI_signal"] = "SELL (overbought)"
    else:
        out["indicators"]["RSI_signal"] = "HOLD"

    # 2) MACD (oscillator)
    macd_obj = MACD(close=close, window_slow=26, window_fast=12, window_sign=9)
    macd_line = macd_obj.macd()
    macd_signal = macd_obj.macd_signal()
    macd_hist = macd_obj.macd_diff()
    m_last = float(macd_line.iloc[-1])
    s_last = float(macd_signal.iloc[-1])
    h_last = float(macd_hist.iloc[-1])
    out["indicators"]["MACD"] = round(m_last, 4)
    out["indicators"]["MACD_signal_line"] = round(s_last, 4)
    out["indicators"]["MACD_hist"] = round(h_last, 4)
    if m_last > s_last and h_last > 0:
        buy += 1
        out["indicators"]["MACD_signal"] = "BUY (bullish crossover)"
    elif m_last < s_last and h_last < 0:
        sell += 1
        out["indicators"]["MACD_signal"] = "SELL (bearish crossover)"
    else:
        out["indicators"]["MACD_signal"] = "HOLD"

    # 3) Stochastic Oscillator (oscillator)
    stoch = StochasticOscillator(high=high, low=low, close=close, window=14, smooth_window=3)
    k = stoch.stoch()
    d = stoch.stoch_signal()
    k_last = float(k.iloc[-1])
    d_last = float(d.iloc[-1])
    out["indicators"]["Stoch %K"] = round(k_last, 2)
    out["indicators"]["Stoch %D"] = round(d_last, 2)
    if k_last < 20 and k_last > d_last:
        buy += 1
        out["indicators"]["Stoch_signal"] = "BUY (oversold turn)"
    elif k_last > 80 and k_last < d_last:
        sell += 1
        out["indicators"]["Stoch_signal"] = "SELL (overbought turn)"
    else:
        out["indicators"]["Stoch_signal"] = "HOLD"

    # 4) ADX (oscillator / trend strength)
    adx = ADXIndicator(high=high, low=low, close=close, window=14).adx()
    adx_last = float(adx.iloc[-1])
    out["indicators"]["ADX(14)"] = round(adx_last, 2)
    # ADX е сила на тренд (не директно buy/sell), ќе го користиме за "HOLD ако слаб тренд"
    if adx_last < 20:
        out["indicators"]["ADX_signal"] = "HOLD (weak trend)"
    else:
        out["indicators"]["ADX_signal"] = "Trend is strong"

    # 5) CCI (oscillator)
    cci = CCIIndicator(high=high, low=low, close=close, window=20).cci()
    cci_last = float(cci.iloc[-1])
    out["indicators"]["CCI(20)"] = round(cci_last, 2)
    if cci_last < -100:
        buy += 1
        out["indicators"]["CCI_signal"] = "BUY (very low)"
    elif cci_last > 100:
        sell += 1
        out["indicators"]["CCI_signal"] = "SELL (very high)"
    else:
        out["indicators"]["CCI_signal"] = "HOLD"

    # 6) SMA (moving average)
    sma20 = SMAIndicator(close=close, window=20).sma_indicator()
    sma50 = SMAIndicator(close=close, window=50).sma_indicator()
    sma20_last = float(sma20.iloc[-1])
    sma50_last = float(sma50.iloc[-1])
    out["indicators"]["SMA20"] = round(sma20_last, 4)
    out["indicators"]["SMA50"] = round(sma50_last, 4)
    if sma20_last > sma50_last:
        buy += 1
        out["indicators"]["SMA_signal"] = "BUY (SMA20 > SMA50)"
    elif sma20_last < sma50_last:
        sell += 1
        out["indicators"]["SMA_signal"] = "SELL (SMA20 < SMA50)"
    else:
        out["indicators"]["SMA_signal"] = "HOLD"

    # 7) EMA (moving average)
    ema20 = EMAIndicator(close=close, window=20).ema_indicator()
    ema50 = EMAIndicator(close=close, window=50).ema_indicator()
    ema20_last = float(ema20.iloc[-1])
    ema50_last = float(ema50.iloc[-1])
    out["indicators"]["EMA20"] = round(ema20_last, 4)
    out["indicators"]["EMA50"] = round(ema50_last, 4)
    if ema20_last > ema50_last:
        buy += 1
        out["indicators"]["EMA_signal"] = "BUY (EMA20 > EMA50)"
    elif ema20_last < ema50_last:
        sell += 1
        out["indicators"]["EMA_signal"] = "SELL (EMA20 < EMA50)"
    else:
        out["indicators"]["EMA_signal"] = "HOLD"

    # 8) WMA (moving average)
    wma20 = WMAIndicator(close=close, window=20).wma()
    wma50 = WMAIndicator(close=close, window=50).wma()
    wma20_last = float(wma20.iloc[-1])
    wma50_last = float(wma50.iloc[-1])
    out["indicators"]["WMA20"] = round(wma20_last, 4)
    out["indicators"]["WMA50"] = round(wma50_last, 4)
    if wma20_last > wma50_last:
        buy += 1
        out["indicators"]["WMA_signal"] = "BUY (WMA20 > WMA50)"
    elif wma20_last < wma50_last:
        sell += 1
        out["indicators"]["WMA_signal"] = "SELL (WMA20 < WMA50)"
    else:
        out["indicators"]["WMA_signal"] = "HOLD"

    # 9) Bollinger Bands (moving average / volatility)
    bb = BollingerBands(close=close, window=20, window_dev=2)
    bb_high = bb.bollinger_hband()
    bb_low = bb.bollinger_lband()
    close_last = float(close.iloc[-1])
    bb_h_last = float(bb_high.iloc[-1])
    bb_l_last = float(bb_low.iloc[-1])

    out["indicators"]["BB_upper"] = round(bb_h_last, 4)
    out["indicators"]["BB_lower"] = round(bb_l_last, 4)
    if close_last < bb_l_last:
        buy += 1
        out["indicators"]["BB_signal"] = "BUY (below lower band)"
    elif close_last > bb_h_last:
        sell += 1
        out["indicators"]["BB_signal"] = "SELL (above upper band)"
    else:
        out["indicators"]["BB_signal"] = "HOLD"

    # 10) Volume SMA (moving average of volume)
    v_sma20 = vol.rolling(20).mean()
    v_last = float(vol.iloc[-1])
    v_sma_last = float(v_sma20.iloc[-1])
    out["indicators"]["Vol_SMA20"] = round(v_sma_last, 4)
    if v_last > v_sma_last * 1.2:
        out["indicators"]["VOL_SMA_signal"] = "High volume"
    else:
        out["indicators"]["VOL_SMA_signal"] = "Normal volume"

    out["signal"] = _signal_from_counts(buy, sell)
    out["buy_votes"] = buy
    out["sell_votes"] = sell
    return out


def build_technical_analysis(symbol: str) -> dict:
    """
    Returns analysis for 1D, 1W, 1M based on DB candles.
    """
    symbol = symbol.upper()

    qs = Candle.objects.filter(symbol=symbol).order_by("date").values(
        "date", "open", "high", "low", "close", "volume", "quote_volume"
    )

    data = list(qs)
    if not data:
        return {"symbol": symbol, "error": "No data for this symbol."}

    df = pd.DataFrame(data)
    df["date"] = pd.to_datetime(df["date"])
    df = df.set_index("date").sort_index()

    # daily
    df_d = df.copy()

    # weekly (resample)
    df_w = df.resample("W").agg({
        "open": "first",
        "high": "max",
        "low": "min",
        "close": "last",
        "volume": "sum",
        "quote_volume": "sum",
    }).dropna()

    # monthly (resample)
    df_m = df.resample("M").agg({
        "open": "first",
        "high": "max",
        "low": "min",
        "close": "last",
        "volume": "sum",
        "quote_volume": "sum",
    }).dropna()



    charts = {
        "daily": _build_chart_payload(df_d, max_points=220),
        "weekly": _build_chart_payload(df_w, max_points=180),
        "monthly": _build_chart_payload(df_m, max_points=120),
    }

    return {
        "symbol": symbol,
        "daily": _calc_signals_for_frame(df_d),
        "weekly": _calc_signals_for_frame(df_w),
        "monthly": _calc_signals_for_frame(df_m),
        "charts": charts,
        "counts": {
            "daily_rows": len(df_d),
            "weekly_rows": len(df_w),
            "monthly_rows": len(df_m),
        }
    }



def _series_to_list(s, decimals=6):
    # безопасно за JSON и template
    out = []
    for x in s:
        if x is None or (isinstance(x, float) and (np.isnan(x) or np.isinf(x))):
            out.append(None)
        else:
            try:
                out.append(round(float(x), decimals))
            except:
                out.append(None)
    return out


def _build_chart_payload(df, max_points=220):
    """
    враќа серии за Chart.js за даден df (index=date)
    """
    if df is None or len(df) < 60:
        return {"error": "Not enough points for charts."}

    df = df.tail(max_points).copy()

    close = df["close"]
    high = df["high"]
    low = df["low"]
    vol = df["volume"]

    # MA + BB
    sma20 = SMAIndicator(close=close, window=20).sma_indicator()
    ema20 = EMAIndicator(close=close, window=20).ema_indicator()
    bb = BollingerBands(close=close, window=20, window_dev=2)
    bb_u = bb.bollinger_hband()
    bb_l = bb.bollinger_lband()

    # RSI
    rsi = RSIIndicator(close=close, window=14).rsi()

    # MACD
    macd_obj = MACD(close=close, window_slow=26, window_fast=12, window_sign=9)
    macd_line = macd_obj.macd()
    macd_signal = macd_obj.macd_signal()
    macd_hist = macd_obj.macd_diff()

    labels = [d.strftime("%Y-%m-%d") for d in df.index]

    return {
        "labels": labels,
        "close": _series_to_list(close, 4),
        "sma20": _series_to_list(sma20, 4),
        "ema20": _series_to_list(ema20, 4),
        "bb_upper": _series_to_list(bb_u, 4),
        "bb_lower": _series_to_list(bb_l, 4),
        "rsi": _series_to_list(rsi, 2),
        "macd": _series_to_list(macd_line, 4),
        "macd_signal": _series_to_list(macd_signal, 4),
        "macd_hist": _series_to_list(macd_hist, 4),
        "volume": _series_to_list(vol, 4),
    }