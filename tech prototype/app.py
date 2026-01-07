from flask import Flask, render_template, url_for, redirect
import pandas as pd
import os
from datetime import datetime
import sqlite3
from database import DB_FILE
from crypto_facade import CryptoAnalyticsFacade

app = Flask(__name__)

#single entry point for all the logic
facade = CryptoAnalyticsFacade()

#configuration paths
DATA_FOLDER = os.path.join(os.path.dirname(__file__), 'data')
SYMBOLS_FILE = os.path.join(DATA_FOLDER, 'filter_1_symbols.csv')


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
                "SELECT date, close FROM historical_data WHERE symbol = ? ORDER BY date DESC LIMIT 2",
                (symbol,)
            )
            two_latest_rows = cursor.fetchall()

            price_display = "N/A"
            last_updated_display = "N/A"
            daily_change_value = "N/A"
            daily_change_percent = "N/A"

            if two_latest_rows:
                latest_data_row = two_latest_rows[0]
                price_display = f"${float(latest_data_row['close']):.2f}"
                last_updated_display = latest_data_row['date']

                if len(two_latest_rows) == 2:
                    previous_close = float(two_latest_rows[1]['close'])
                    current_close = float(two_latest_rows[0]['close'])
                    if previous_close != 0:
                        daily_change_value_raw = current_close - previous_close
                        daily_change_percent_raw = (daily_change_value_raw / previous_close) * 100
                        daily_change_value = f"{daily_change_value_raw:+.2f}"
                        daily_change_percent = f"{daily_change_percent_raw:+.2f}%"

            if(price_display != "N/A"):
                crypto_summaries.append({
                    'symbol': symbol,
                    'price': price_display,
                    'daily_change': daily_change_value,
                    'daily_change_percent': daily_change_percent,
                    'last_updated': last_updated_display
                })

    except sqlite3.Error as e:
        print(f"Database error loading dashboard data: {e}")
    finally:
        if conn:
            conn.close()
    return crypto_summaries

@app.route('/')
def dashboard():
    """
        Main dashboard route.
        Uses the facade to load simple summaries for the crypto list.
    """
    all_cryptos = load_dashboard_data_simple(limit=20)

    last_updated_display = datetime.now().strftime('%Y-%m-%d')
    if all_cryptos and 'last_updated' in all_cryptos[0]:
        last_updated_display = all_cryptos[0]['last_updated']

    return render_template('dashboard.html', cryptos=all_cryptos, last_updated=last_updated_display)


# @app.route('/details/<symbol>')
# def crypto_details(symbol):
#     details_data = load_crypto_full_history_for_display(symbol.upper())
#     if details_data:
#         return render_template('details.html', crypto=details_data)
#     return "Crypto not found", 404


@app.route('/details/<symbol>')
def crypto_details(symbol):
    """
        Detailed view for a specific cryptocurrency.
        All data (LSTM, Sentiment, On-Chain, Technical) is fetched via the Facade.
    """
    details_data = facade.get_complete_details(symbol.upper())

    if details_data:
        return render_template('details.html', crypto=details_data)

    return "Crypto not found", 404

if __name__ == '__main__':
    app.run(debug=True)