from flask import Flask, render_template, url_for, redirect
import pandas as pd
import os
from datetime import datetime

from technical_analysis import apply_indicators
from signals import generate_signal
from timeframes import resample_timeframe

try:
    from lstm_module.prediction_service import predict_next_price_lstm

    lstm_active = True
    print("LSTM Module loaded successfully.")
except ImportError as e:
    print(f"LSTM Module not found: {e}")
    lstm_active = False

app = Flask(__name__)

DATA_FOLDER = os.path.join(os.path.dirname(__file__), 'data')
SYMBOLS_FILE = os.path.join(DATA_FOLDER, 'filter_1_symbols.csv')
TIME_FRAMES = ['1D', '1W', '1M']



def get_signal_for_timeframe(df_original, timeframe):

    if df_original.empty:
        return {"trend": "N/A", "signal": "N/A", "analysis": None}

    if timeframe == '1D':
        df = df_original.copy()
    else:
        df = resample_timeframe(df_original, timeframe)

    if df.empty or len(df) < 20:
        return {"trend": "N/A", "signal": "N/A", "analysis": None}

    df = apply_indicators(df)

    latest = df.iloc[-1]
    signal = generate_signal(latest)

    analysis_data = {
        'RSI': f"{latest.get('RSI', float('nan')):.2f}",
        'MACD': f"{latest.get('MACD', float('nan')):.2f}",
        'STOCH': f"{latest.get('STOCH', float('nan')):.2f}",
        'ADX': f"{latest.get('ADX', float('nan')):.2f}",
        'CCI': f"{latest.get('CCI', float('nan')):.2f}",
        'SMA': f"{latest.get('SMA', float('nan')):.2f}",
        'EMA': f"{latest.get('EMA', float('nan')):.2f}",
        'WMA': f"{latest.get('WMA', float('nan')):.2f}"
    }

    return {
        'trend': "Bullish" if signal == "BUY" else "Bearish" if signal == "SELL" else "Neutral",
        'signal': signal,
        'analysis': analysis_data
    }


def load_dashboard_data_simple(limit=None):

    crypto_summaries = []
    if not os.path.exists(SYMBOLS_FILE):
        return crypto_summaries

    try:
        symbols_df = pd.read_csv(SYMBOLS_FILE)
        symbols = symbols_df['symbol'].tolist()
        if limit:
            symbols = symbols[:limit]

        for symbol in symbols:
            file_path = os.path.join(DATA_FOLDER, f"{symbol}.csv")
            if not os.path.exists(file_path):
                continue

            try:
                df = pd.read_csv(file_path)
                if df.empty:
                    continue

                df['Date'] = pd.to_datetime(df['Date'])

                analysis_1d = get_signal_for_timeframe(df, '1D')
                analysis_1w = get_signal_for_timeframe(df, '1W')
                analysis_1m = get_signal_for_timeframe(df, '1M')

                latest = df.iloc[-1]

                crypto_summaries.append({
                    'symbol': symbol,
                    'price': f"${latest['Close']:.2f}",
                    'trend_1d': analysis_1d['trend'],
                    'signal_1d': analysis_1d['signal'],
                    'signal_1w': analysis_1w['signal'],
                    'signal_1m': analysis_1m['signal'],
                    'last_updated': latest['Date'].strftime('%Y-%m-%d')
                })
            except Exception as e:
                print(f"Error processing {symbol}: {e}")

    except Exception as e:
        print(f"Error reading symbols file: {e}")

    return crypto_summaries


def load_crypto_full_history_for_display(symbol):

    file_path = os.path.join(DATA_FOLDER, f"{symbol}.csv")
    if not os.path.exists(file_path):
        return None

    try:
        df = pd.read_csv(file_path)
        if df.empty:
            return None

        df['Date'] = pd.to_datetime(df['Date'])

        analysis_data = {}
        for tf in TIME_FRAMES:
            analysis_data[tf] = get_signal_for_timeframe(df, tf)

        lstm_prediction = "N/A"
        if lstm_active:
            try:
                last_30_prices = df['Close'].tail(30).tolist()
                predicted_val = predict_next_price_lstm(last_30_prices)
                lstm_prediction = f"${predicted_val:.2f}"
            except Exception as e:
                print(f"LSTM Prediction failed for {symbol}: {e}")
                lstm_prediction = "Error"

        display_cols = ['Date', 'Open', 'High', 'Low', 'Close', 'Volume']
        history = df[display_cols].tail(10).to_dict(orient='records')

        for h in history:
            if isinstance(h['Date'], pd.Timestamp):
                h['Date'] = h['Date'].strftime('%Y-%m-%d')

        latest = df.iloc[-1]

        return {
            'symbol': symbol,
            'price': f"${latest['Close']:.2f}",
            'last_updated': latest['Date'].strftime('%Y-%m-%d'),
            'full_history': history,
            'analysis': analysis_data,
            'lstm_prediction': lstm_prediction
        }
    except Exception as e:
        print(f"Error reading details for {symbol}: {e}")
        return None



@app.route('/')
def dashboard():
    all_cryptos = load_dashboard_data_simple(limit=20)

    last_updated_display = datetime.now().strftime('%d.%m.%Y')
    if all_cryptos:
        last_updated_display = all_cryptos[0]['last_updated']

    return render_template(
        'dashboard.html',
        cryptos=all_cryptos,
        last_updated=last_updated_display,
        timeframes=TIME_FRAMES
    )


@app.route('/details/<symbol>')
def crypto_details(symbol):
    details_data = load_crypto_full_history_for_display(symbol.upper())
    if details_data:

        return render_template('details.html', crypto=details_data)
    return "Crypto not found", 404


if __name__ == '__main__':
    pd.options.mode.chained_assignment = None
    app.run(debug=True)