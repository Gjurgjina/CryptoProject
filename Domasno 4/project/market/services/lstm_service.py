import pandas as pd
from ..models import Candle
from .lstm_forecast import train_lstm_from_df


def load_df(symbol: str) -> pd.DataFrame:
    symbol = symbol.upper()

    qs = (
        Candle.objects
        .filter(symbol=symbol)
        .order_by("date")
        .values("date", "open", "high", "low", "close", "volume")
    )

    rows = list(qs)
    if not rows:
        raise ValueError(f"Нема податоци во база за {symbol}. Прво кликни Fetch Data.")

    df = pd.DataFrame(rows)

    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")

    # rename за LSTM
    df = df.rename(columns={
        "open": "Open",
        "high": "High",
        "low": "Low",
        "close": "Close",
        "volume": "Volume",
    })

    for c in ["Open", "High", "Low", "Close", "Volume"]:
        df[c] = df[c].astype(float)

    return df


def run_lstm(symbol="BTCUSDT", lookback=30, tail_n=1500):
    df = load_df(symbol).tail(tail_n)

    model, history, metrics, (y_real, y_pred), future_close = train_lstm_from_df(
        df,
        lookback=lookback
    )

    return {
        "symbol": symbol,
        "metrics": metrics,
        "pairs": list(zip(y_real, y_pred))[-20:],
        "future_close": [float(x) for x in future_close],
    }

