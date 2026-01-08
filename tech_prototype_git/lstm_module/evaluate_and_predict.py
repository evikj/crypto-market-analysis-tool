import numpy as np
import pandas as pd
import joblib
from keras.models import load_model
from sklearn.metrics import mean_squared_error, r2_score, mean_absolute_percentage_error
import math
import matplotlib.pyplot as plt
import sqlite3
import os
from datetime import datetime, timedelta


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LSTM_MODULE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(LSTM_MODULE_DIR, 'lstm_crypto_model.h5')
SCALER_PATH = os.path.join(LSTM_MODULE_DIR, 'scaler.gz')
DB_FILE = os.path.join(BASE_DIR, 'data', 'crypto_analysis.db')

COIN_SYMBOL_FOR_EVALUATION = 'BTCUSDT'
LOOKBACK = 30
SPLIT_RATIO = 0.70

_model = None
_scaler = None

def _load_resources():
    global _model, _scaler
    if _model is None or _scaler is None:
        if not os.path.exists(MODEL_PATH) or not os.path.exists(SCALER_PATH):
            print(f"ГРЕШКА: LSTM модел или скалер не се пронајдени на {LSTM_MODULE_DIR}.")
            return False
        try:
            _model = load_model(MODEL_PATH)
            _scaler = joblib.load(SCALER_PATH)
            print("LSTM модел и скалер успешно вчитани (prediction_service).")
            return True
        except Exception as e:
            print(f"ГРЕШКА при вчитување на LSTM моделот во prediction_service: {e}")
            raise e
    return True

def fetch_data_for_evaluation(symbol):
    print(f"Fetching evaluation data for {symbol} from DB...")
    conn = None
    try:
        conn = sqlite3.connect(DB_FILE)
        df = pd.read_sql_query(f"SELECT date, close FROM historical_data WHERE symbol = '{symbol}' ORDER BY date ASC", conn)
        df['date'] = pd.to_datetime(df['date'])
        df.set_index('date', inplace=True)
        return df[['close']]
    except sqlite3.Error as e:
        print(f"Database error fetching evaluation data for {symbol}: {e}")
        return pd.DataFrame()
    finally:
        if conn:
            conn.close()

def save_lstm_evaluation_results(symbol, evaluation_date, rmse, mape, r2):
    conn = None
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute('''
                        INSERT OR REPLACE INTO lstm_predictions (symbol, date, predicted_price, rmse, mape, r2_score)
                        VALUES (?, ?, ?, ?, ?, ?)
                    ''', (symbol, evaluation_date, None, float(rmse), float(mape), float(r2)))
        conn.commit()
        print(f"LSTM evaluation results saved to DB for {symbol}.")
    except sqlite3.Error as e:
        print(f"Database error saving evaluation results for {symbol}: {e}")
    finally:
        if conn:
            conn.close()

def save_lstm_prediction(symbol, prediction_date, predicted_price, rmse=None, mape=None, r2_score=None):
    conn = None
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute('''
                        INSERT OR REPLACE INTO lstm_predictions (symbol, date, predicted_price, rmse, mape, r2_score)
                        VALUES (?, ?, ?, ?, ?, ?)
                    ''', (symbol, prediction_date, float(predicted_price), rmse, mape, r2_score))
        conn.commit()
        print(f"LSTM prediction for {symbol} on {prediction_date} saved to DB.")
    except sqlite3.Error as e:
        print(f"Database error saving prediction for {symbol}: {e}")
    finally:
        if conn:
            conn.close()


def evaluate_model():
    if not _load_resources():
        return

    if not os.path.exists(DB_FILE):
        print(f"Базата на податоци не постои на {DB_FILE}. Ве молиме извршете database.py и main.py прво.")
        return

    model = _model
    scaler = _scaler

    df = fetch_data_for_evaluation(COIN_SYMBOL_FOR_EVALUATION)
    if df.empty or len(df) < LOOKBACK + 1:
        print(f"Нема доволно податоци за {COIN_SYMBOL_FOR_EVALUATION} во базата за евалуација.")
        return

    data = df[['close']].values
    scaled_data = scaler.transform(data)

    split_idx = int(len(data) * SPLIT_RATIO)
    test_data = scaled_data[split_idx - LOOKBACK:, :]

    X_test = []
    y_test_actual = data[split_idx:, :]

    for i in range(LOOKBACK, len(test_data)):
        X_test.append(test_data[i - LOOKBACK:i, 0])

    X_test = np.array(X_test)
    X_test = np.reshape(X_test, (X_test.shape[0], X_test.shape[1], 1))

    predictions = model.predict(X_test)
    predictions = scaler.inverse_transform(predictions)

    rmse = math.sqrt(mean_squared_error(y_test_actual, predictions))
    mape = mean_absolute_percentage_error(y_test_actual, predictions)
    r2 = r2_score(y_test_actual, predictions)

    print("=== EVALUATION RESULTS ===")
    print(f"RMSE (Root Mean Squared Error): {rmse}")
    print(f"MAPE (Mean Absolute Percentage Error): {mape}")
    print(f"R-squared Score: {r2}")

    eval_date = datetime.now().strftime('%Y-%m-%d')
    save_lstm_evaluation_results(COIN_SYMBOL_FOR_EVALUATION, eval_date, rmse, mape, r2)

    plt.figure(figsize=(16, 8))
    plt.title(f'LSTM Model - {COIN_SYMBOL_FOR_EVALUATION}')
    plt.plot(y_test_actual, label='Real price', color='blue')
    plt.plot(predictions, label='Predicted price', color='red')
    plt.legend()
    plt.savefig(os.path.join(LSTM_MODULE_DIR, 'lstm_evaluation_chart.png'))
    print(f"Графикот е зачуван како '{os.path.join(LSTM_MODULE_DIR, 'lstm_evaluation_chart.png')}'")


def predict_future_price(symbol, last_n_days_prices=None):
    if not _load_resources():
        return None

    model = _model
    scaler = _scaler

    if last_n_days_prices is None:
        conn = None
        try:
            conn = sqlite3.connect(DB_FILE)
            cursor = conn.cursor()
            cursor.execute(
                f"SELECT close FROM historical_data WHERE symbol = '{symbol}' ORDER BY date DESC LIMIT {LOOKBACK}"
            )
            prices_from_db = [row[0] for row in cursor.fetchall()]
            prices_from_db.reverse()
            if len(prices_from_db) != LOOKBACK:
                print(f"Нема доволно историски податоци за {symbol} за предвидување (потребни {LOOKBACK}).")
                return None
            last_n_days_prices = prices_from_db
        except sqlite3.Error as e:
            print(f"Database error fetching data for prediction for {symbol}: {e}")
            return None
        finally:
            if conn:
                conn.close()

    if len(last_n_days_prices) < LOOKBACK:
        raise ValueError(f"LSTM моделот бара точно {LOOKBACK} цени, а пронајде {len(last_n_days_prices)}.")

    input_data = np.array(last_n_days_prices[-LOOKBACK:]).reshape(-1, 1)
    scaled_input = scaler.transform(input_data)

    X_input = scaled_input.reshape(1, LOOKBACK, 1)

    predicted_scaled = model.predict(X_input, verbose=0)
    predicted_price = scaler.inverse_transform(predicted_scaled)

    prediction_date = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
    save_lstm_prediction(symbol, prediction_date, predicted_price[0][0])

    return float(predicted_price[0][0])


if __name__ == "__main__":
    if not os.path.exists(DB_FILE):
        print(f"Базата на податоци не постои на {DB_FILE}. Ве молиме извршете database.py и main.py прво.")
        exit()

    print("\n=== EVALUATING LSTM MODEL ===")
    evaluate_model()

    print("\n=== MAKING FUTURE PREDICTION (for BTCUSDT) ===")
    future_price = predict_future_price(COIN_SYMBOL_FOR_EVALUATION)
    if future_price is not None:
        print(f"Prediction for tomorrow ({COIN_SYMBOL_FOR_EVALUATION}): {future_price:.2f}")
    else:
        print("Failed to make a prediction.")