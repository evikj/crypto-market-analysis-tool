import numpy as np
import pandas as pd
import yfinance as yf
import joblib

from sklearn.preprocessing import MinMaxScaler
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Dense, LSTM, Dropout

COIN = 'BTC-USD'
LOOKBACK = 30
SPLIT_RATIO = 0.70

def fetch_data_mock():
    print(f"Fetching data for {COIN}...")
    df = yf.download(COIN, start='2022-01-01', end='2024-12-01')
    #Open, High, Low, Close, Volume.
    return df[['Close']]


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

    df = fetch_data_mock()


    X, y, scaler = prepare_data(df)


    training_size = int(len(X) * SPLIT_RATIO)
    X_train, y_train = X[:training_size], y[:training_size]
    X_test, y_test = X[training_size:], y[training_size:]

    print(f"Train set {X_train.shape}, Test set: {X_test.shape}")


    model = create_model()
    print("Training started...")
    model.fit(X_train, y_train, batch_size=32, epochs=20, validation_data=(X_test, y_test))


    model.save('lstm_crypto_model.h5')
    joblib.dump(scaler, 'scaler.gz')

    print("\nSuccessfully saved model and scaler.")
    print(" 'lstm_crypto_model.h5' 'scaler.gz' ")