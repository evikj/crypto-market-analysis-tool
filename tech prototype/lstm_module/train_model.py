import numpy as np
import pandas as pd
import yfinance as yf
import joblib
import sqlite3
import os
from sklearn.preprocessing import MinMaxScaler
from keras.models import Sequential
from keras.layers import Dense, LSTM, Dropout

COIN_SYMBOL_FOR_TRAINING = 'BTCUSDT'
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_FILE = os.path.join(BASE_DIR, 'data', 'crypto_analysis.db')
LOOKBACK = 30
SPLIT_RATIO = 0.70

def fetch_data_from_db(symbol):
    print(f"Fetching data for {symbol} from DB for training...")
    conn = None
    try:
        conn = sqlite3.connect(DB_FILE)
        df = pd.read_sql_query(f"SELECT date, close FROM historical_data WHERE symbol = '{symbol}' ORDER BY date ASC", conn)
        df['date'] = pd.to_datetime(df['date'])
        df.set_index('date', inplace=True)
        return df[['close']]
    except sqlite3.Error as e:
        print(f"Database error fetching data for {symbol}: {e}")
        return pd.DataFrame()
    finally:
        if conn:
            conn.close()

def prepare_data(df):
    data = df.values
    scaler = MinMaxScaler(feature_range=(0, 1))
    scaled_data = scaler.fit_transform(data)

    X, y = [], []
    for i in range(LOOKBACK, len(scaled_data)):
        X.append(scaled_data[i - LOOKBACK:i, 0])
        y.append(scaled_data[i, 0])

    X, y = np.array(X), np.array(y)
    # Reshape LSTM: (samples, time steps, features)
    X = np.reshape(X, (X.shape[0], X.shape[1], 1))

    return X, y, scaler



def create_model():
    model = Sequential()

    model.add(LSTM(units=50, return_sequences=True, input_shape=(LOOKBACK, 1)))
    model.add(Dropout(0.2))

    model.add(LSTM(units=50, return_sequences=False))
    model.add(Dropout(0.2))

    model.add(Dense(units=25))
    model.add(Dense(units=1))

    model.compile(optimizer='adam', loss='mean_squared_error')
    return model


if __name__ == "__main__":
    if not os.path.exists(DB_FILE):
        print(f"Базата на податоци не постои на {DB_FILE}. Ве молиме извршете database.py и main.py прво.")
        exit()

    df = fetch_data_from_db(COIN_SYMBOL_FOR_TRAINING)
    if df.empty or len(df) < LOOKBACK + 1:
        print(
            f"Нема доволно податоци за {COIN_SYMBOL_FOR_TRAINING} во базата за тренирање. Потребно: {LOOKBACK + 1} дена.")
        exit()

    X, y, scaler = prepare_data(df)

    training_size = int(len(X) * SPLIT_RATIO)
    X_train, y_train = X[:training_size], y[:training_size]
    X_test, y_test = X[training_size:], y[training_size:]

    print(f"Train set {X_train.shape}, Test set: {X_test.shape}")

    model = create_model()
    print("Training started...")
    model.fit(X_train, y_train, batch_size=32, epochs=20, validation_data=(X_test, y_test))

    model_save_path = os.path.join(os.path.dirname(__file__), 'lstm_crypto_model.h5')
    scaler_save_path = os.path.join(os.path.dirname(__file__), 'scaler.gz')

    model.save(model_save_path)
    joblib.dump(scaler, scaler_save_path)

    print("\nSuccessfully saved model and scaler.")
    print(f" '{model_save_path}' and '{scaler_save_path}' ")