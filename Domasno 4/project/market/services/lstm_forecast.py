import numpy as np
import pandas as pd

from sklearn.preprocessing import MinMaxScaler
from sklearn.metrics import mean_squared_error, r2_score

import tensorflow as tf
from tensorflow.keras import Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout
from tensorflow.keras.callbacks import EarlyStopping


def make_sequences(data_2d: np.ndarray, target_col_idx: int, lookback: int = 30):
    """
    data_2d: shape (n_samples, n_features) already scaled
    returns:
        X: (n_sequences, lookback, n_features)
        y: (n_sequences,)
    """
    X, y = [], []
    for i in range(lookback, len(data_2d)):
        X.append(data_2d[i - lookback:i, :])
        y.append(data_2d[i, target_col_idx])
    return np.array(X), np.array(y)


def forecast_next_n_days(model, scaler, data_scaled, close_idx, lookback, n_days=7):
    """
    Iterативно предвидување на следни n_days close вредности.
    Напомена: за features освен Close користи последната позната вредност.
    """
    window = data_scaled[-lookback:].copy()  # (lookback, n_features)
    preds_scaled = []

    for _ in range(n_days):
        x = window.reshape(1, lookback, window.shape[1])
        pred_close_scaled = float(model.predict(x, verbose=0).reshape(-1)[0])
        preds_scaled.append(pred_close_scaled)

        new_row = window[-1].copy()          # копирај последен ред
        new_row[close_idx] = pred_close_scaled  # замени Close со предвиденото

        window = np.vstack([window[1:], new_row])

    dummy = np.zeros((n_days, window.shape[1]))
    dummy[:, close_idx] = preds_scaled
    future_close = scaler.inverse_transform(dummy)[:, close_idx]

    return future_close


def train_lstm_from_df(df: pd.DataFrame, lookback: int = 30):
    """
    Очекува колони: Open, High, Low, Close, Volume
    Split: 70% train, 30% validation
    Loss: MSE
    Metrics: RMSE, MAPE, R2
    """
    feature_cols = ["Open", "High", "Low", "Close", "Volume"]
    for c in feature_cols:
        if c not in df.columns:
            raise ValueError(f"Недостасува колона '{c}'. Имаш: {list(df.columns)}")

    data = df[feature_cols].values.astype(float)

    scaler = MinMaxScaler()
    data_scaled = scaler.fit_transform(data)

    close_idx = feature_cols.index("Close")

    X, y = make_sequences(data_scaled, target_col_idx=close_idx, lookback=lookback)

    if len(X) < 20:
        raise ValueError("Нема доволно податоци за LSTM. Потребни се повеќе редови во CSV.")

    split = int(len(X) * 0.7)
    X_train, y_train = X[:split], y[:split]
    X_val, y_val = X[split:], y[split:]

    model = Sequential([
        LSTM(64, return_sequences=True, input_shape=(X.shape[1], X.shape[2])),
        Dropout(0.2),
        LSTM(32),
        Dropout(0.2),
        Dense(1)
    ])

    model.compile(optimizer="adam", loss="mse")

    es = EarlyStopping(monitor="val_loss", patience=5, restore_best_weights=True)

    history = model.fit(
        X_train, y_train,
        validation_data=(X_val, y_val),
        epochs=30,
        batch_size=32,
        callbacks=[es],
        verbose=0
    )

    y_pred_scaled = model.predict(X_val, verbose=0).reshape(-1)

    # inverse transform за Close (само Close колона)
    dummy = np.zeros((len(y_val), len(feature_cols)))
    dummy[:, close_idx] = y_val
    y_real = scaler.inverse_transform(dummy)[:, close_idx]

    dummy2 = np.zeros((len(y_pred_scaled), len(feature_cols)))
    dummy2[:, close_idx] = y_pred_scaled
    y_pred = scaler.inverse_transform(dummy2)[:, close_idx]

    rmse = float(np.sqrt(mean_squared_error(y_real, y_pred)))
    mape = float(np.mean(np.abs((y_real - y_pred) / (y_real + 1e-9))) * 100.0)
    r2 = float(r2_score(y_real, y_pred))

    metrics = {"RMSE": rmse, "MAPE": mape, "R2": r2}

    # ✅ Future prediction (следни 7 дена)
    future_close = forecast_next_n_days(
        model=model,
        scaler=scaler,
        data_scaled=data_scaled,
        close_idx=close_idx,
        lookback=lookback,
        n_days=7
    )

    return model, history, metrics, (y_real, y_pred), future_close

