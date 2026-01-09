# Main_App/lstm_module/predictor_factory.py
import requests
import os
from abc import ABC, abstractmethod

# Патеката до микросервисот.
# За локално тестирање користи 'http://localhost:5001/predict'
# Кога ќе биде во Docker, ќе користиме 'http://lstm-service:5001/predict'
LSTM_SERVICE_URL = os.getenv('LSTM_SERVICE_URL', 'http://localhost:5001/predict')


class CryptoPredictor(ABC):
    @abstractmethod
    def get_prediction(self, symbol, cursor):
        pass


class LSTMPredictor(CryptoPredictor):
    def get_prediction(self, symbol, cursor):
        # 1. Прво проверуваме во базата дали веќе имаме предикција за денес
        cursor.execute(
            "SELECT predicted_price FROM lstm_predictions WHERE symbol = ? ORDER BY date DESC LIMIT 1",
            (symbol,)
        )
        res = cursor.fetchone()
        if res and res['predicted_price'] is not None:
            return f"${float(res['predicted_price']):.2f}"

        # 2. Ако нема, земаме 30 дена историја од базата
        cursor.execute(
            "SELECT close FROM historical_data WHERE symbol = ? ORDER BY date DESC LIMIT 30",
            (symbol,)
        )
        rows = cursor.fetchall()

        if len(rows) == 30:
            prices = [row['close'] for row in rows]
            prices.reverse()

            try:
                # 3. ПОВИКУВАЊЕ НА МИКРОСЕРВИСОТ (АПИ Комуникација)
                payload = {'symbol': symbol, 'prices': prices}
                response = requests.post(LSTM_SERVICE_URL, json=payload, timeout=5)

                if response.status_code == 200:
                    val = response.json().get('prediction')
                    return f"${val:.2f} (from Microservice)"
                else:
                    error_msg = response.json().get('message', 'Unknown Error')
                    return f"Error: {error_msg}"
            except requests.exceptions.ConnectionError:
                return "Microservice Offline"
            except Exception as e:
                return f"Prediction Failed: {str(e)}"

        return "Not enough history (30 days needed)"


class NullPredictor(CryptoPredictor):
    def get_prediction(self, symbol, cursor):
        return "N/A (No model trained)"


class PredictorFactory:
    @staticmethod
    def get_predictor(symbol):
        # Логика за одлучување кој модел да се користи
        if 'BTC' in symbol.upper():
            return LSTMPredictor()
        return NullPredictor()