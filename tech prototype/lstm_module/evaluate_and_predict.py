import numpy as np
import pandas as pd
import yfinance as yf
import joblib
from tensorflow.keras.models import load_model
from sklearn.metrics import mean_squared_error, r2_score, mean_absolute_percentage_error
import math
import matplotlib.pyplot as plt


COIN = 'BTC-USD'
LOOKBACK = 30


def evaluate_model():

    model = load_model('lstm_crypto_model.h5')
    scaler = joblib.load('scaler.gz')


    df = yf.download(COIN, start='2022-01-01', end='2024-12-01')
    data = df[['Close']].values
    scaled_data = scaler.transform(data)


    split_idx = int(len(data) * 0.70)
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


    plt.figure(figsize=(16, 8))
    plt.title(f'LSTM Model - {COIN}')
    plt.plot(y_test_actual, label='Real price', color='blue')
    plt.plot(predictions, label='Predicted price', color='red')
    plt.legend()
    plt.savefig('lstm_evaluation_chart.png')
    print("Графикот е зачуван како 'lstm_evaluation_chart.png'")


def predict_future_price(last_30_days_prices):

    model = load_model('lstm_crypto_model.h5')
    scaler = joblib.load('scaler.gz')


    input_data = np.array(last_30_days_prices).reshape(-1, 1)
    scaled_input = scaler.transform(input_data)


    X_input = scaled_input.reshape(1, LOOKBACK, 1)


    prediction = model.predict(X_input)
    final_price = scaler.inverse_transform(prediction)

    return final_price[0][0]


if __name__ == "__main__":
    evaluate_model()


    mock_data = [95000 + i * 10 for i in range(30)]
    future_price = predict_future_price(mock_data)
    print(f"\nPrediction for tomorrow: {future_price:.2f}")