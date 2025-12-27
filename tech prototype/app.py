from flask import Flask, render_template, url_for, redirect
import pandas as pd
import os
from datetime import datetime, timedelta
import sqlite3
from database import DB_FILE

# Импорти за аналитички модули
from lstm_module.prediction_service import predict_next_price_lstm
from analytics_module.sentiment_analyzer import analyze_sentiment
from on_chain.on_chain_metrics import get_on_chain_metrics

# from technical_analysis_module.technical_indicators import calculate_technical_indicators_for_symbol # ИСКОМЕНТИРАН ИМПОРТ ЗА ТЕХНИЧКА АНАЛИЗА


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

        # --- КОРЕКЦИЈА: Земи ги последните 10 записи за графикон и табела ---
        cursor.execute(
            "SELECT date, open, high, low, close, volume FROM historical_data WHERE symbol = ? ORDER BY date DESC LIMIT 10",
            # LIMIT 10, DESC за најновите
            (symbol,)
        )
        full_history_rows_for_display = cursor.fetchall()  # Ова сега се најновите 10 записи

        # Иницијализација на променливи
        history_for_table = []
        chart_labels = []
        chart_data_points = []
        latest_data = {'close': None, 'date': 'N/A'}  # Default вредности

        if full_history_rows_for_display:  # Проверка дали има податоци
            # За табела: Ги имаме најновите 10. Сакаме најновите да се на врвот.
            # Тие веќе се ORDER BY DESC, па нема потреба од reverse().
            history_for_table = [dict(row) for row in full_history_rows_for_display]

            # За графикон: Сакаме најстарите од овие 10 да се први, па најновите последни.
            # Затоа ќе направиме reverse() за chart_labels и chart_data_points
            chart_labels = [row['date'] for row in full_history_rows_for_display]
            chart_data_points = [float(row['close']) for row in full_history_rows_for_display]
            chart_labels.reverse()  # Најстарите прво за графикон
            chart_data_points.reverse()  # Најстарите прво за графикон

            latest_data = full_history_rows_for_display[0]  # Земи ги најновите податоци (првиот елемент по DESC)

        # --- КРАЈ НА КОРЕКЦИЈА ---

        # --- LSTM Предвидување Логика ---
        future_prediction = "N/A"
        if symbol == 'BTCUSDT':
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
                        future_prediction = f"${predicted_val:.2f} (Ad-hoc)"
                    except Exception as e:
                        print(f"Ad-hoc LSTM prediction failed for {symbol}: {e}")
                        future_prediction = "Ad-hoc Failed"
                else:
                    future_prediction = "Not enough history for LSTM (need 30 days)"
        else:
            future_prediction = "N/A (Model trained only for BTCUSDT)"
        # --- Крај на LSTM Предвидување Логика ---

        # --- Sentiment Анализа Логика ---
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
            sentiment_analysis_results['score'] = round(float(saved_sentiment['sentiment_score']), 3) if \
            saved_sentiment['sentiment_score'] is not None else 'N/A'
            sentiment_analysis_results['label'] = saved_sentiment['sentiment_label'] if saved_sentiment[
                                                                                            'sentiment_label'] is not None else 'N/A'
            sentiment_analysis_results['headlines'] = [saved_sentiment['raw_text']] if saved_sentiment[
                                                                                           'raw_text'] is not None else []
            if sentiment_analysis_results['label'] == 'POSITIVE':
                sentiment_analysis_results['color'] = "text-success"
            elif sentiment_analysis_results['label'] == 'NEGATIVE':
                sentiment_analysis_results['color'] = "text-danger"
            else:
                sentiment_analysis_results['color'] = "text-warning"
        else:
            try:
                sa_results = analyze_sentiment(symbol)
                if sa_results:
                    sentiment_analysis_results = sa_results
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
        # --- Крај на Sentiment Анализа Логика ---

        # --- On-Chain Анализа Логика ---
        on_chain_analysis_results = {
            'Active Addresses': "N/A", 'Transaction Count': "N/A", 'Hash Rate': "N/A",
            'Whale Count': "N/A", 'NVT Ratio': "N/A", 'TVL (USD)': "N/A"
        }
        conn_local = None
        try:
            conn_local = get_db_connection()
            cursor_local = conn_local.cursor()

            cursor_local.execute(
                """SELECT active_addresses, transaction_count, hash_rate_thps, whale_count, nvt_ratio, tvl 
                   FROM on_chain_metrics WHERE symbol = ? AND date = ?""",
                (symbol, datetime.now().strftime('%Y-%m-%d'))
            )
            saved_metrics_row = cursor_local.fetchone()

            if saved_metrics_row:
                raw_metrics = dict(saved_metrics_row)
            else:
                print(f"On-Chain metrics not found for {symbol} in DB for today. Attempting to calculate and save...")
                raw_metrics = get_on_chain_metrics(symbol)

            if raw_metrics:
                on_chain_analysis_results[
                    'Active Addresses'] = f"{int(raw_metrics.get('active_addresses', 0)):,}" if raw_metrics.get(
                    'active_addresses') is not None else "N/A"
                on_chain_analysis_results[
                    'Transaction Count'] = f"{int(raw_metrics.get('transaction_count', 0)):,}" if raw_metrics.get(
                    'transaction_count') is not None else "N/A"

                hash_rate_val = raw_metrics.get('hash_rate_thps')
                if hash_rate_val is not None:
                    if hash_rate_val >= 1000000:
                        on_chain_analysis_results['Hash Rate'] = f"{float(hash_rate_val) / 1000000:.2f} EH/s"
                    else:
                        on_chain_analysis_results['Hash Rate'] = f"{float(hash_rate_val):.2f} TH/s"
                elif symbol == 'ETHUSDT':
                    on_chain_analysis_results['Hash Rate'] = "N/A (PoS)"
                else:
                    on_chain_analysis_results['Hash Rate'] = "N/A"

                on_chain_analysis_results[
                    'Whale Count'] = f"{int(raw_metrics.get('whale_count', 0)):,}" if raw_metrics.get(
                    'whale_count') is not None else "N/A"
                on_chain_analysis_results[
                    'NVT Ratio'] = f"{float(raw_metrics.get('nvt_ratio', 0)):.2f}" if raw_metrics.get(
                    'nvt_ratio') is not None else "N/A"
                on_chain_analysis_results['TVL (USD)'] = f"${float(raw_metrics.get('tvl', 0)):,.2f}" if raw_metrics.get(
                    'tvl') is not None else "N/A"

        except sqlite3.Error as e:
            print(f"Database error reading/calculating On-Chain metrics for {symbol}: {e}")
            on_chain_analysis_results = {
                'Active Addresses': "N/A", 'Transaction Count': "N/A", 'Hash Rate': "N/A",
                'Whale Count': "N/A", 'NVT Ratio': "N/A", 'TVL (USD)': "N/A"
            }
        except Exception as e:
            print(f"General error during On-Chain Metrics for {symbol}: {e}")
            on_chain_analysis_results = {
                'Active Addresses': "N/A", 'Transaction Count': "N/A", 'Hash Rate': "N/A",
                'Whale Count': "N/A", 'NVT Ratio': "N/A", 'TVL (USD)': "N/A"
            }
        finally:
            if conn_local:
                conn_local.close()
        # --- Крај на On-Chain Анализа Логика ---

        # --- Technical Analysis Logic (PLACEHOLDERS) ---
        technical_analysis_results = {
            '1D': {'Overall_Signal': 'N/A', 'Indicators': {'RSI': 'N/A', 'MACD': 'N/A'}},
            '1W': {'Overall_Signal': 'N/A', 'Indicators': {'RSI': 'N/A', 'MACD': 'N/A'}},
            '1M': {'Overall_Signal': 'N/A', 'Indicators': {'RSI': 'N/A', 'MACD': 'N/A'}}
        }
        # --- End Technical Analysis Logic ---

        details = {
            'symbol': symbol,
            'price': f"${latest_data['close']:.2f}",
            'last_updated': latest_data['date'],
            'full_history': history_for_table,
            'chart_data_points': chart_data_points,
            'chart_labels': chart_labels,
            'lstm_prediction': future_prediction,
            'sentiment_results': sentiment_analysis_results,
            'on_chain_results': on_chain_analysis_results,
            'technical_results': technical_analysis_results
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

    last_updated_display = datetime.now().strftime('%Y-%m-%d')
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