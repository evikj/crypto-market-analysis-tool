from flask import Flask, render_template, url_for, redirect
import pandas as pd
import os
from datetime import datetime, timedelta
import sqlite3
from database import DB_FILE


from lstm_module.prediction_service import predict_next_price_lstm
from analytics_module.sentiment_analyzer import analyze_sentiment
from on_chain.on_chain_metrics import get_on_chain_metrics

app = Flask(__name__)

DATA_FOLDER = os.path.join(os.path.dirname(__file__), 'data')
SYMBOLS_FILE = os.path.join(DATA_FOLDER, 'filter_1_symbols.csv')

LSTM_LOOKBACK = 30


def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def save_sentiment_results_to_db(symbol, date, source, score, label, raw_text):
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO sentiment_results (symbol, date, source, sentiment_score, sentiment_label, raw_text)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (symbol, date, source, score, label, raw_text))
        conn.commit()
        print(f"Sentiment results for {symbol} saved to DB.")
    except sqlite3.Error as e:
        print(f"Database error saving sentiment results for {symbol}: {e}")
    finally:
        if conn:
            conn.close()


def load_dashboard_data_simple(limit=None):
    crypto_summaries = []
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        symbols_to_fetch = []
        if os.path.exists(SYMBOLS_FILE):
            symbols_df = pd.read_csv(SYMBOLS_FILE)
            symbols_to_fetch = symbols_df['symbol'].tolist()
            if limit:
                symbols_to_fetch = symbols_to_fetch[:limit]

        for symbol in symbols_to_fetch:
            cursor.execute(
                "SELECT date, close FROM historical_data WHERE symbol = ? ORDER BY date DESC LIMIT 1",
                (symbol,)
            )
            latest_data = cursor.fetchone()
            if latest_data:
                crypto_summaries.append({
                    'symbol': symbol,
                    'price': f"${latest_data['close']:.2f}",
                    'trend': "N/A",
                    'signal': "N/A",
                    'last_updated': latest_data['date']
                })
    except sqlite3.Error as e:
        print(f"Database error loading dashboard data: {e}")
    finally:
        if conn:
            conn.close()
    return crypto_summaries


def load_crypto_full_history_for_display(symbol):
    details = None
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT date, open, high, low, close, volume FROM historical_data WHERE symbol = ? ORDER BY date DESC LIMIT 10",
            (symbol,)
        )
        full_history_rows = cursor.fetchall()

        if full_history_rows:
            history_for_display = [dict(row) for row in full_history_rows]
            history_for_display.reverse()

            cursor.execute(
                "SELECT date, close FROM historical_data WHERE symbol = ? ORDER BY date DESC LIMIT 1",
                (symbol,)
            )
            latest_data = cursor.fetchone()

            future_prediction = "N/A"
            cursor.execute(
                "SELECT predicted_price FROM lstm_predictions WHERE symbol = ? ORDER BY date DESC LIMIT 1",
                (symbol,)
            )
            lstm_res = cursor.fetchone()
            if lstm_res and lstm_res['predicted_price'] is not None:
                try:
                    predicted_val_float = float(str(lstm_res['predicted_price']))
                    future_prediction = f"${predicted_val_float:.2f}"
                except (ValueError, TypeError) as conv_err:
                    print(
                        f"Error converting LSTM predicted_price to float for {symbol}: {conv_err}. Value: {lstm_res['predicted_price']}")
                    future_prediction = "Conversion Error"
            else:
                cursor.execute(
                    "SELECT close FROM historical_data WHERE symbol = ? ORDER BY date DESC LIMIT ?",
                    (symbol, LSTM_LOOKBACK)
                )
                last_n_days_close_prices = [row['close'] for row in cursor.fetchall()]
                last_n_days_close_prices.reverse()
                if len(last_n_days_close_prices) == LSTM_LOOKBACK:
                    try:
                        predicted_val = predict_next_price_lstm(last_n_days_close_prices)
                        future_prediction = f"${predicted_val:.2f} "
                    except Exception as e:
                        print(f"Ad-hoc LSTM prediction failed for {symbol}: {e}")
                        future_prediction = "Ad-hoc Failed"
                else:
                    future_prediction = "Not enough history for LSTM (need 30 days)"

            sentiment_analysis_results = {
                'score': "N/A",
                'label': "N/A",
                'color': "text-secondary",
                'headlines': []
            }

            cursor.execute(
                "SELECT sentiment_score, sentiment_label, raw_text FROM sentiment_results WHERE symbol = ? ORDER BY date DESC LIMIT 1",
                (symbol,)
            )
            saved_sentiment = cursor.fetchone()
            if saved_sentiment:
                sentiment_analysis_results['score'] = round(saved_sentiment['sentiment_score'], 3)
                sentiment_analysis_results['label'] = saved_sentiment['sentiment_label']
                sentiment_analysis_results['headlines'] = [saved_sentiment['raw_text']]
                if saved_sentiment['sentiment_label'] == 'POSITIVE':
                    sentiment_analysis_results['color'] = "text-success"
                elif saved_sentiment['sentiment_label'] == 'NEGATIVE':
                    sentiment_analysis_results['color'] = "text-danger"
                else:
                    sentiment_analysis_results['color'] = "text-warning"
            else:

                try:
                    sa_results = analyze_sentiment(symbol)
                    sentiment_analysis_results = sa_results
                    # Зачувај ги резултатите во DB
                    save_sentiment_results_to_db(
                        symbol=symbol,
                        date=datetime.now().strftime('%Y-%m-%d'),
                        source='GNews/TextBlob',
                        score=sa_results['score'],
                        label=sa_results['label'],
                        raw_text=' '.join(sa_results['headlines'])
                    )
                except Exception as e:
                    print(f"Sentiment analysis failed for {symbol}: {e}")

            on_chain_data = None
            try:
                # Ова ќе врати вистински податоци за BTC, а симулирани за другите
                on_chain_data = get_on_chain_metrics(symbol)
            except Exception as e:
                print(f"On-Chain fetch failed for {symbol}: {e}")
                on_chain_data = {
                    'active_addresses': "N/A",
                    'transaction_count': "N/A",
                    'hash_rate': "N/A",
                    'whale_count': "N/A",
                    'nvt_ratio': "N/A"
                }


            details = {
                'symbol': symbol,
                'price': f"${latest_data['close']:.2f}",
                'last_updated': latest_data['date'],
                'full_history': history_for_display,
                'lstm_prediction': future_prediction,
                'sentiment_results': sentiment_analysis_results
            }
    except sqlite3.Error as e:
        print(f"Database error loading crypto details for {symbol}: {e}")
    finally:
        if conn:
            conn.close()
    return details


@app.route('/')
def dashboard():
    all_cryptos = load_dashboard_data_simple(limit=20)

    last_updated_display = datetime.now().strftime('%d.%m.%Y')
    if all_cryptos and 'last_updated' in all_cryptos[0]:
        last_updated_display = all_cryptos[0]['last_updated']

    return render_template('dashboard.html', cryptos=all_cryptos, last_updated=last_updated_display)


@app.route('/details/<symbol>')
def crypto_details(symbol):
    details_data = load_crypto_full_history_for_display(symbol.upper())
    if details_data:
        return render_template('details.html', crypto=details_data)
    return "Crypto not found", 404


if __name__ == '__main__':
    app.run(debug=True)