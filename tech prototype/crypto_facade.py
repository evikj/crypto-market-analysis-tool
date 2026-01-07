import sqlite3
import os
import pandas as pd
from datetime import datetime
from database import DB_FILE

#existing modules
from lstm_module.predictor_factory import PredictorFactory
from analytics_module.sentiment_analyzer import analyze_sentiment
from on_chain.on_chain_metrics import get_on_chain_metrics
from technical_analysis.technical_indicators_calculator import calculate_and_store_technical_indicators_for_symbol
from technical_analysis.signals_generator import SignalGenerator


class CryptoAnalyticsFacade:
    def __init__(self):
        self.signal_generator = SignalGenerator()

    def _get_db_connection(self):
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        return conn

    def get_complete_details(self, symbol):
        """
        Orchestrates the gathering of all crypto analytics.
        This is the main entry point for the Facade.
        """
        conn = self._get_db_connection()
        cursor = conn.cursor()

        try:
            # 1. Historical Data & Basic Info
            history_data = self._fetch_historical_data(symbol, cursor)
            if not history_data['latest_data']:
                return None  # Symbol not found

            # 2. LSTM Predictions (using Factory Pattern)
            prediction = self._get_predictions(symbol, cursor)

            # 3. Sentiment Analysis (DB lookup + live fallback)
            sentiment = self._get_sentiment_analysis(symbol, cursor)

            # 4. On-Chain Metrics
            on_chain = self._get_on_chain_metrics(symbol, cursor)

            # 5. Technical Analysis (using Strategy Pattern)
            technical = self._get_technical_analysis(symbol, cursor, history_data['latest_data'])

            # Final consolidation of all modules
            return {
                'symbol': symbol,
                'price': f"${history_data['latest_data']['close']:.2f}",
                'last_updated': history_data['latest_data']['date'],
                'full_history': history_data['history_for_table'],
                'chart_data_points': history_data['chart_data_points'],
                'chart_labels': history_data['chart_labels'],
                'lstm_prediction': prediction,
                'sentiment_results': sentiment,
                'on_chain_results': on_chain,
                'technical_results': technical
            }

        finally:
            conn.close()

    def _fetch_historical_data(self, symbol, cursor):
        """Fetches and formats historical prices and chart points."""
        cursor.execute(
            "SELECT date, open, high, low, close, volume FROM historical_data WHERE symbol = ? ORDER BY date DESC LIMIT 10",
            (symbol,)
        )
        rows = cursor.fetchall()

        if not rows:
            return {'latest_data': None}

        history_for_table = [dict(row) for row in rows]
        chart_labels = [row['date'] for row in rows]
        chart_data_points = [float(row['close']) for row in rows]

        # Reverse for chronological chart display
        chart_labels.reverse()
        chart_data_points.reverse()

        return {
            'history_for_table': history_for_table,
            'chart_labels': chart_labels,
            'chart_data_points': chart_data_points,
            'latest_data': rows[0]
        }

    def _get_predictions(self, symbol, cursor):
        """Uses the PredictorFactory to determine future price movement."""
        predictor = PredictorFactory.get_predictor(symbol)
        return predictor.get_prediction(symbol, cursor)

    def _get_sentiment_analysis(self, symbol, cursor):
        """Handles sentiment retrieval from DB or triggers live analysis."""
        cursor.execute(
            "SELECT sentiment_score, sentiment_label, raw_text FROM sentiment_results WHERE symbol = ? ORDER BY date DESC LIMIT 1",
            (symbol,)
        )
        saved = cursor.fetchone()

        if saved:
            label = saved['sentiment_label'] or 'N/A'
            color = "text-success" if label == 'POSITIVE' else "text-danger" if label == 'NEGATIVE' else "text-warning"
            return {
                'score': round(float(saved['sentiment_score']), 3) if saved['sentiment_score'] else 'N/A',
                'label': label,
                'color': color,
                'headlines': [saved['raw_text']] if saved['raw_text'] else []
            }

        # Fallback to live analysis if not in DB
        try:
            return analyze_sentiment(symbol)
        except:
            return {'score': 'N/A', 'label': 'N/A', 'color': 'text-secondary', 'headlines': []}

    def _get_on_chain_metrics(self, symbol, cursor):
        """Retrieves active addresses, whale counts, and other blockchain data."""
        today = datetime.now().strftime('%Y-%m-%d')
        cursor.execute(
            "SELECT * FROM on_chain_metrics WHERE symbol = ? AND date = ?",
            (symbol, today)
        )
        row = cursor.fetchone()

        metrics = dict(row) if row else get_on_chain_metrics(symbol)

        if not metrics:
            return {k: "N/A" for k in
                    ['Active Addresses', 'Transaction Count', 'Hash Rate', 'Whale Count', 'NVT Ratio', 'TVL (USD)']}

        # Format metrics for display
        hash_rate = "N/A"
        hr_val = metrics.get('hash_rate_thps')
        if hr_val:
            hash_rate = f"{float(hr_val) / 1e6:.2f} EH/s" if hr_val >= 1e6 else f"{float(hr_val):.2f} TH/s"
        elif symbol == 'ETHUSDT':
            hash_rate = "N/A (PoS)"

        return {
            'Active Addresses': f"{int(metrics.get('active_addresses', 0)):,}" if metrics.get(
                'active_addresses') else "N/A",
            'Transaction Count': f"{int(metrics.get('transaction_count', 0)):,}" if metrics.get(
                'transaction_count') else "N/A",
            'Hash Rate': hash_rate,
            'Whale Count': f"{int(metrics.get('whale_count', 0)):,}" if metrics.get('whale_count') else "N/A",
            'NVT Ratio': f"{float(metrics.get('nvt_ratio', 0)):.2f}" if metrics.get('nvt_ratio') else "N/A",
            'TVL (USD)': f"${float(metrics.get('tvl', 0)):,.2f}" if metrics.get('tvl') else "N/A"
        }

    def _get_technical_analysis(self, symbol, cursor, latest_data):
        """Calculates indicators and generates signals using the Strategy pattern."""
        cursor.execute(
            "SELECT timeframe, indicator_name, value FROM technical_indicators WHERE symbol = ? ORDER BY date DESC, timeframe",
            (symbol,)
        )
        ta_rows = cursor.fetchall()

        if not ta_rows:
            calculate_and_store_technical_indicators_for_symbol(symbol)
            return self._get_technical_analysis(symbol, cursor, latest_data)  # Retry once

        ta_by_timeframe = {}
        current_close = float(latest_data['close']) if latest_data else None

        for row in ta_rows:
            tf = row['timeframe']
            if tf not in ta_by_timeframe:
                ta_by_timeframe[tf] = {'Overall_Signal': 'HOLD', 'Indicators': {}}

            # Strategy Pattern Call
            signal = self.signal_generator.generate(
                row['indicator_name'], row['value'],
                current_close_price=current_close,
                macd_signal_line=ta_by_timeframe[tf]['Indicators'].get('MACD_Signal')
            )

            ta_by_timeframe[tf]['Indicators'][row['indicator_name']] = round(float(row['value']), 3)
            if signal in ['BUY', 'SELL']:
                ta_by_timeframe[tf]['Overall_Signal'] = signal

        return ta_by_timeframe