import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import json
import os

# -----------------------------
# Config (Railway safe)
# -----------------------------
CURRENCY_PAIR = "EURUSD=X"
TIMEFRAMES = ["1M", "3M", "5M", "15M", "30M", "1H"]
MAX_HISTORY = 300              # keep file small
JSON_FILE = "forecast.json"

# -----------------------------
def fetch_forex():
    df = yf.download(
        CURRENCY_PAIR,
        start=datetime.now() - timedelta(hours=2),
        interval="1m",
        progress=False
    ).reset_index()
    return df

# -----------------------------
def add_features(df):
    df["Macro_Score"] = df["Close"].pct_change().rolling(3).mean().fillna(0)
    df["News_Sentiment"] = 0.1  # placeholder
    return df

# -----------------------------
def resample_forex(df, timeframe):
    tf_map = {
        "1M": "1T", "3M": "3T", "5M": "5T",
        "15M": "15T", "30M": "30T", "1H": "1H"
    }
    df_resampled = df.resample(tf_map[timeframe], on="Date").agg({
        "Open": "first",
        "High": "max",
        "Low": "min",
        "Close": "last",
        "Volume": "sum"
    })
    df_resampled["Return"] = df_resampled["Close"].pct_change()
    return df_resampled.reset_index()

# -----------------------------
def confidence_meter(signal, macro, last_return, sentiment):
    confidence = 0
    if (signal == "Buy" and macro > 0) or (signal == "Sell" and macro < 0):
        confidence += 1
    if (signal == "Buy" and last_return > 0) or (signal == "Sell" and last_return < 0):
        confidence += 1
    if (signal == "Buy" and sentiment > 0) or (signal == "Sell" and sentiment < 0):
        confidence += 1
    meter = "".join(["█" if i < confidence else "░" for i in range(3)])
    return confidence, meter

# -----------------------------
def load_history():
    if os.path.exists(JSON_FILE):
        try:
            with open(JSON_FILE, "r") as f:
                return json.load(f)
        except:
            return {tf: [] for tf in TIMEFRAMES}
    return {tf: [] for tf in TIMEFRAMES}

# -----------------------------
def save_history(data):
    with open(JSON_FILE, "w") as f:
        json.dump(data, f, indent=2)

# -----------------------------
def generate_forecast():
    df = fetch_forex()
    df = add_features(df)
    df["Date"] = pd.to_datetime(df["Datetime"] if "Datetime" in df else df["Date"])

    history = load_history()

    for tf in TIMEFRAMES:
        df_tf = resample_forex(df, tf)
        if len(df_tf) < 2:
            continue

        i = len(df_tf) - 1
        macro = df_tf["Macro_Score"].iloc[i]
        last_return = df_tf["Return"].iloc[i - 1]
        sentiment = df_tf["News_Sentiment"].iloc[i]

        signal = "Buy" if df_tf["Return"].iloc[i] > 0 else "Sell"
        confidence, meter = confidence_meter(signal, macro, last_return, sentiment)

        entry = {
            "Date": df_tf["Date"].iloc[i].strftime("%Y-%m-%d %H:%M"),
            "Close": float(df_tf["Close"].iloc[i]),
            "Signal": signal,
            "Confidence": confidence,
            "Meter": meter
        }

        history[tf].append(entry)
        if len(history[tf]) > MAX_HISTORY:
            history[tf] = history[tf][-MAX_HISTORY:]

    save_history(history)
    print("forecast.json updated")

# -----------------------------
if __name__ == "__main__":
    generate_forecast()
