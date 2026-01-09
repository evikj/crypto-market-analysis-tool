# LSTM_Service/evaluate_and_predict.py
import numpy as np
import joblib
from keras.models import load_model
from sklearn.metrics import mean_squared_error, r2_score, mean_absolute_percentage_error
import math
import os

# Тргнати се сите sqlite3 импорти и функции за зачувување во база

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, 'lstm_crypto_model.h5')
SCALER_PATH = os.path.join(BASE_DIR, 'scaler.gz')


def run_evaluation(prices_actual, prices_predicted):
    """Едноставна функција за пресметка на метрики без база."""
    rmse = math.sqrt(mean_squared_error(prices_actual, prices_predicted))
    mape = mean_absolute_percentage_error(prices_actual, prices_predicted)
    r2 = r2_score(prices_actual, prices_predicted)

    return {
        "rmse": rmse,
        "mape": mape,
        "r2": r2
    }