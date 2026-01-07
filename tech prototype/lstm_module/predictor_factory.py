from abc import ABC, abstractmethod
import sqlite3
import os
try:
    # app.py
    from lstm_module.prediction_service import predict_next_price_lstm
except ImportError:
    # testing
    from prediction_service import predict_next_price_lstm

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_FILE = os.path.join(BASE_DIR, 'data', 'crypto_analysis.db')


#interface
class CryptoPredictor(ABC):
    @abstractmethod
    def get_prediction(self, symbol, cursor):
        pass


# implementation for btc and all next models
class LSTMPredictor(CryptoPredictor):
    def get_prediction(self, symbol, cursor):
        #check if there is a prediction result
        cursor.execute(
            "SELECT predicted_price FROM lstm_predictions WHERE symbol = ? ORDER BY date DESC LIMIT 1",
            (symbol,)
        )
        res = cursor.fetchone()

        if res and res['predicted_price'] is not None:
            return f"${float(res['predicted_price']):.2f}"

        # Ad-hoc logic
        cursor.execute(
            "SELECT close FROM historical_data WHERE symbol = ? ORDER BY date DESC LIMIT 30",
            (symbol,)
        )
        rows = cursor.fetchall()
        if len(rows) == 30:
            prices = [row['close'] for row in rows]
            prices.reverse()
            try:
                val = predict_next_price_lstm(prices)
                return f"${val:.2f} (Ad-hoc)"
            except Exception:
                return "Ad-hoc Failed"

        return "Not enough history (30 days needed)"


# implementation for currencies that we don't have a model for
class NullPredictor(CryptoPredictor):
    def get_prediction(self, symbol, cursor):
        return "N/A (No model trained)"


# FACTORY
class PredictorFactory:
    @staticmethod
    def get_predictor(symbol):
        # what model is for what symbol
        if symbol == 'BTCUSDT':
            return LSTMPredictor()

        return NullPredictor()