# Main_App/crypto_facade.py

import sqlite3
import os
import pandas as pd
import requests  # Додадено за микросервисна комуникација
from datetime import datetime
from database import DB_FILE

from lstm_module.predictor_factory import PredictorFactory
from analytics_module.sentiment_analyzer import analyze_sentiment
from on_chain.on_chain_metrics import get_on_chain_metrics

# Дефинирање на URL-то за Техничка Анализа микросервисот
TA_SERVICE_URL = os.getenv('TA_SERVICE_URL', 'http://localhost:5002/analyze')


class CryptoAnalyticsFacade:
    def __init__(self):
        # Тргнат е SignalGenerator бидејќи тој сега е во Technical_Analysis_Service
        pass

    def _get_db_connection(self):
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        return conn

    def get_dashboard_summaries(self, symbols_file, limit=20):
        """Fetches simple data for the main dashboard table."""
        if not os.path.exists(symbols_file):
            return []

        symbols_df = pd.read_csv(symbols_file)
        symbols_to_fetch = symbols_df['symbol'].tolist()[:limit] if limit else symbols_df['symbol'].tolist()

        summaries = []
        conn = self._get_db_connection()
        cursor = conn.cursor()
        try:
            for symbol in symbols_to_fetch:
                cursor.execute(
                    "SELECT date, close FROM historical_data WHERE symbol = ? ORDER BY date DESC LIMIT 2",
                    (symbol,)
                )
                rows = cursor.fetchall()
                if rows:
                    latest_close = float(rows[0]['close'])
                    change_val, change_pct = "N/A", "N/A"
                    if len(rows) == 2:
                        prev_close = float(rows[1]['close'])
                        diff = latest_close - prev_close
                        change_val = f"{diff:+.2f}"
                        change_pct = f"{(diff / prev_close) * 100:+.2f}%"

                    summaries.append({
                        'symbol': symbol,
                        'price': f"${latest_close:.2f}",
                        'daily_change': change_val,
                        'daily_change_percent': change_pct,
                        'last_updated': rows[0]['date']
                    })
            return summaries
        finally:
            conn.close()

    def get_complete_details(self, symbol):
        """Orchestrates all analytics for the details page."""
        conn = self._get_db_connection()
        cursor = conn.cursor()
        try:
            history_data = self._fetch_historical_data(symbol, cursor)
            if not history_data['latest_data']: return None

            return {
                'symbol': symbol,
                'price': f"${history_data['latest_data']['close']:.2f}",
                'last_updated': history_data['latest_data']['date'],
                'full_history': history_data['history_for_table'],
                'chart_data_points': history_data['chart_data_points'],
                'chart_labels': history_data['chart_labels'],
                'lstm_prediction': self._get_predictions(symbol, cursor),
                'sentiment_results': self._get_sentiment_analysis(symbol, cursor, conn),
                'on_chain_results': self._get_on_chain_metrics(symbol, cursor),
                'technical_results': self._get_technical_analysis(symbol, cursor, history_data['latest_data'])
            }
        finally:
            conn.close()

    # --- Private Helper Methods ---

    def _fetch_historical_data(self, symbol, cursor):
        cursor.execute(
            "SELECT date, open, high, low, close, volume FROM historical_data WHERE symbol = ? ORDER BY date DESC LIMIT 10",
            (symbol,))
        rows = cursor.fetchall()
        if not rows: return {'latest_data': None}

        labels = [row['date'] for row in rows]
        prices = [float(row['close']) for row in rows]
        labels.reverse()
        prices.reverse()

        return {
            'history_for_table': [dict(row) for row in rows],
            'chart_labels': labels,
            'chart_data_points': prices,
            'latest_data': rows[0]
        }

    def _get_predictions(self, symbol, cursor):
        predictor = PredictorFactory.get_predictor(symbol)
        return predictor.get_prediction(symbol, cursor)

    def _get_sentiment_analysis(self, symbol, cursor, conn):
        cursor.execute(
            "SELECT sentiment_score, sentiment_label, raw_text FROM sentiment_results WHERE symbol = ? ORDER BY date DESC LIMIT 1",
            (symbol,))
        saved = cursor.fetchone()

        if saved:
            label = saved['sentiment_label'] or 'N/A'
            color = "text-success" if label == 'POSITIVE' else "text-danger" if label == 'NEGATIVE' else "text-warning"
            score_val = 'N/A'
            if saved['sentiment_score'] is not None:
                try:
                    score_val = round(float(saved['sentiment_score']), 3)
                except:
                    score_val = 'N/A'

            return {'score': score_val, 'label': label, 'color': color,
                    'headlines': [saved['raw_text']] if saved['raw_text'] else []}

        try:
            res = analyze_sentiment(symbol)
            cursor.execute('''INSERT OR REPLACE INTO sentiment_results (symbol, date, source, sentiment_score, sentiment_label, raw_text)
                              VALUES (?, ?, ?, ?, ?, ?)''',
                           (symbol, datetime.now().strftime('%Y-%m-%d'), 'GNews', res['score'], res['label'],
                            ' '.join(res['headlines'])))
            conn.commit()
            return res
        except:
            return {'score': 'N/A', 'label': 'N/A', 'color': 'text-secondary', 'headlines': []}

    def _get_on_chain_metrics(self, symbol, cursor):
        today = datetime.now().strftime('%Y-%m-%d')
        cursor.execute("SELECT * FROM on_chain_metrics WHERE symbol = ? AND date = ?", (symbol, today))
        row = cursor.fetchone()
        metrics = dict(row) if row else get_on_chain_metrics(symbol)
        if not metrics: return {k: "N/A" for k in ['Active Addresses', 'Whale Count', 'NVT Ratio', 'TVL (USD)']}

        return {
            'Active Addresses': f"{int(metrics.get('active_addresses', 0)):,}" if metrics.get(
                'active_addresses') else "N/A",
            'Whale Count': f"{int(metrics.get('whale_count', 0)):,}" if metrics.get('whale_count') else "N/A",
            'NVT Ratio': f"{float(metrics.get('nvt_ratio', 0)):.2f}" if metrics.get('nvt_ratio') else "N/A",
            'TVL (USD)': f"${float(metrics.get('tvl', 0)):,.2f}" if metrics.get('tvl') else "N/A"
        }

    def _get_technical_analysis(self, symbol, cursor, latest_data):
        """
        Рефакторирано: Користи локална база, а ако податоците недостасуваат, повикува ТА Микросервис.
        """
        ta_by_timeframe = {}
        timeframes = ['1d', '1w', '1m']

        # Провери дали имаме податоци во базата
        cursor.execute("SELECT COUNT(DISTINCT timeframe) FROM technical_indicators WHERE symbol = ?", (symbol,))
        count = cursor.fetchone()[0]

        if count < 3:
            # АКО НЕМА ПОДАТОЦИ, ПОВИКАЈ ГО МИКРОСЕРВИСОТ
            print(f"Повикувам Technical Analysis Service за {symbol}...")
            cursor.execute(
                "SELECT date, open, high, low, close, volume FROM historical_data WHERE symbol = ? ORDER BY date ASC",
                (symbol,))
            history_rows = [dict(row) for row in cursor.fetchall()]

            try:
                response = requests.post(TA_SERVICE_URL, json={'symbol': symbol, 'history': history_rows}, timeout=15)
                if response.status_code == 200:
                    api_results = response.json().get('analysis', [])
                    return self._process_api_ta_results(api_results)
            except Exception as e:
                print(f"Грешка при комуникација со ТА Микросервис: {e}")
                return {tf: {'Overall_Signal': 'Error', 'Indicators': {}} for tf in timeframes}

        # Ако има податоци во база, извлечи ги (стара логика)
        for tf in timeframes:
            cursor.execute("""
                SELECT indicator_name, value, signal 
                FROM technical_indicators 
                WHERE symbol = ? AND timeframe = ? 
                AND date = (SELECT MAX(date) FROM technical_indicators WHERE symbol = ? AND timeframe = ?)
            """, (symbol, tf, symbol, tf))
            rows = cursor.fetchall()

            ta_by_timeframe[tf] = {'Overall_Signal': 'HOLD', 'Indicators': {}}
            if rows:
                for row in rows:
                    ind, sig, val = row['indicator_name'], row['signal'], row['value']
                    if ind == 'Overall_Signal':
                        ta_by_timeframe[tf]['Overall_Signal'] = sig or 'HOLD'
                    else:
                        ta_by_timeframe[tf]['Indicators'][ind] = round(float(val), 3) if val is not None and str(
                            val).lower() != 'none' else "N/A"
            else:
                ta_by_timeframe[tf] = {'Overall_Signal': 'N/A', 'Indicators': {}}

        return ta_by_timeframe

    def _process_api_ta_results(self, api_results):
        """Помошна функција за пакување на резултатите од АПИ во формат за UI."""
        formatted = {}
        for item in api_results:
            tf = item['timeframe']
            ind = item['indicator']
            sig = item['signal']
            val = item['value']

            if tf not in formatted:
                formatted[tf] = {'Overall_Signal': 'HOLD', 'Indicators': {}}

            if ind == 'Overall_Signal':
                formatted[tf]['Overall_Signal'] = sig
            else:
                formatted[tf]['Indicators'][ind] = round(float(val), 3) if val is not None else "N/A"
        return formatted