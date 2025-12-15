import os
import numpy as np
import joblib
from tensorflow.keras.models import load_model


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, 'lstm_crypto_model.h5')
SCALER_PATH = os.path.join(BASE_DIR, 'scaler.gz')

_model = None
_scaler = None


def _load_resources():

    global _model, _scaler
    if _model is None:
        try:
            _model = load_model(MODEL_PATH)
            _scaler = joblib.load(SCALER_PATH)
        except Exception as e:
            print(f"ГРЕШКА при вчитување на LSTM моделот: {e}")
            raise e


def predict_next_price_lstm(last_30_days_prices):

    _load_resources()

    if len(last_30_days_prices) < 30:
        raise ValueError(f"The LSTM model is looking for exactly 30 prices, and it found {len(last_30_days_prices)}.")

    input_prices = last_30_days_prices[-30:]

    input_np = np.array(input_prices).reshape(-1, 1)
    scaled_input = _scaler.transform(input_np)

    X_input = scaled_input.reshape(1, 30, 1)

    predicted_scaled = _model.predict(X_input, verbose=0)

    predicted_price = _scaler.inverse_transform(predicted_scaled)

    return float(predicted_price[0][0])