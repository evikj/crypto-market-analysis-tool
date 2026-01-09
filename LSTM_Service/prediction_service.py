# LSTM_Service/prediction_service.py
import os
import numpy as np
import joblib
from keras.models import load_model

# Патеките се сега релативни на овој фајл во истата папка
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, 'lstm_crypto_model.h5')
SCALER_PATH = os.path.join(BASE_DIR, 'scaler.gz')

_model = None
_scaler = None

def _load_resources():
    global _model, _scaler
    if _model is None or _scaler is None:
        if not os.path.exists(MODEL_PATH) or not os.path.exists(SCALER_PATH):
            print(f"ГРЕШКА: LSTM модел или скалер не се пронајдени во {BASE_DIR}.")
            return False
        try:
            _model = load_model(MODEL_PATH)
            _scaler = joblib.load(SCALER_PATH)
            return True
        except Exception as e:
            print(f"ГРЕШКА при вчитување: {e}")
            return False
    return True

def predict_next_price_lstm(last_30_days_prices):
    if not _load_resources():
        raise RuntimeError("Моделот не може да се вчита.")

    if len(last_30_days_prices) < 30:
        raise ValueError(f"Потребни се точно 30 цени, а добиени се {len(last_30_days_prices)}.")

    # Логика за обработка
    input_prices = last_30_days_prices[-30:]
    input_np = np.array(input_prices).reshape(-1, 1)
    scaled_input = _scaler.transform(input_np)
    X_input = scaled_input.reshape(1, 30, 1)

    # Предвидување
    predicted_scaled = _model.predict(X_input, verbose=0)
    predicted_price = _scaler.inverse_transform(predicted_scaled)

    return float(predicted_price[0][0])