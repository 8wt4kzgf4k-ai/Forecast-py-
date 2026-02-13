import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import json
import time
import os

# -----------------------------
# Config
# -----------------------------
CURRENCY_PAIR = "EURUSD=X"
TIMEFRAMES = ["1M", "3M", "5M", "15M", "30M", "1H"]
MAX_HISTORY = 500       # max entries per timeframe
CACHE_SECONDS = 60      # update interval
JSON_FILE = "forecast.json"

# -----------------------------
# Fetch recent Forex data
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
# Add macro/news features
# -----------------------------
def add_features(df):
    df['Macro_Score'] = df['Close'].pct_change().rolling(3).mean().fillna(0)
    df['News_Sentiment'] = 0.1  # placeholder
    return df

# -----------------------------
# Resample for each timeframe
# -----------------------------
def resample_forex(df, timeframe):
    tf_map = {"1M": "1T", "3M": "3T", "5M": "5T", "15M": "15T", "30M": "30T", "1H": "1H"}
    pd_tf = tf_map[timeframe]
    df_resampled = df.resample(pd_tf, on='Date').agg({
        'Open': 'first',
        'High': 'max',
        'Low': 'min',
        'Close': 'last',
        'Volume': 'sum'
    })
    df_resampled['Return'] = df_resampled['Close'].pct_change()
    return df_resampled.reset_index()

# -----------------------------
# Signal + confidence meter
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
# Load existing history
# -----------------------------
def load_history():
    if os.path.exists(JSON_FILE):
        try:
            with open(JSON_FILE, "r") as f:
                return json.load(f)
        except:
            return {tf: [] for tf in TIMEFRAMES}
    else:
        return {tf: [] for tf in TIMEFRAMES}

# -----------------------------
# Save history to JSON
# -----------------------------
def save_history(forecast_data):
    with open(JSON_FILE, "w") as f:
        json.dump(forecast_data, f, indent=4)

# -----------------------------
# Generate forecast
# -----------------------------
def generate_forecast():
    df = fetch_forex()
    df = add_features(df)
    df['Date'] = pd.to_datetime(df['Datetime'] if 'Datetime' in df.columns else df['Date'])

    forecast_data = load_history()

    for tf in TIMEFRAMES:
        df_tf = resample_forex(df, tf)
        signals = []
        for i in range(1, len(df_tf)):
            macro = df_tf['Macro_Score'].iloc[i]
            last_return = df_tf['Return'].iloc[i-1]
            sentiment = df_tf['News_Sentiment'].iloc[i]
            signal = "Buy" if df_tf['Return'].iloc[i] > 0 else "Sell"
            confidence, meter = confidence_meter(signal, macro, last_return, sentiment)
            signals.append({
                "Date": df_tf['Date'].iloc[i].strftime("%Y-%m-%d %H:%M"),
                "Close": float(df_tf['Close'].iloc[i]),
                "Signal": signal,
                "Confidence": confidence,
                "Meter": meter
            })
        # Append new signals to history
        forecast_data[tf].extend(signals)
        # Trim oldest if exceeds MAX_HISTORY
        if len(forecast_data[tf]) > MAX_HISTORY:
            forecast_data[tf] = forecast_data[tf][-MAX_HISTORY:]

    save_history(forecast_data)
    print(f"{datetime.now()} - forecast.json updated (history stored).")

# -----------------------------
# Run continuously
# -----------------------------
if __name__ == "__main__":
    while True:
        generate_forecast()
        time.sleep(CACHE_SECONDS)
