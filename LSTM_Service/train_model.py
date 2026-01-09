# LSTM_Service/train_model.py
import numpy as np
import pandas as pd
import joblib
import os
from sklearn.preprocessing import MinMaxScaler
from keras.models import Sequential
from keras.layers import Dense, LSTM, Dropout

LOOKBACK = 30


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


def train_new_model(df_prices):
    """
    Прима DataFrame со колона 'close'.
    Оваа функција може да се повика од API ако сакате ре-тренирање.
    """
    data = df_prices[['close']].values
    scaler = MinMaxScaler(feature_range=(0, 1))
    scaled_data = scaler.fit_transform(data)

    X, y = [], []
    for i in range(LOOKBACK, len(scaled_data)):
        X.append(scaled_data[i - LOOKBACK:i, 0])
        y.append(scaled_data[i, 0])

    X, y = np.array(X), np.array(y)
    X = np.reshape(X, (X.shape[0], X.shape[1], 1))

    model = create_model()
    model.fit(X, y, batch_size=32, epochs=10)

    # Зачувување локално во папката на сервисот
    model.save(os.path.join(os.path.dirname(__file__), 'lstm_crypto_model.h5'))
    joblib.dump(scaler, os.path.join(os.path.dirname(__file__), 'scaler.gz'))
    return "Model trained and saved successfully."

