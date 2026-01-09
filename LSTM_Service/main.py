# LSTM_Service/main.py
from flask import Flask, request, jsonify
from prediction_service import predict_next_price_lstm
import os
from flask_cors import CORS
app = Flask(__name__)
CORS(app)

@app.route('/predict', methods=['POST'])
def predict():
    data = request.get_json()

    if not data:
        return jsonify({"error": "Нема податоци во барањето"}), 400

    symbol = data.get('symbol', 'Unknown')
    prices = data.get('prices', [])

    # Проверка за должина на низата
    if len(prices) < 30:
        return jsonify({
            "status": "error",
            "message": f"Потребни се 30 цени, добиени {len(prices)}"
        }), 400

    # Ограничување само за Bitcoin (како што беше во прототипот)
    if 'BTC' not in symbol.upper():
        return jsonify({
            "status": "error",
            "message": f"Моделот е трениран само за BTC. Не може да предвиди за {symbol}."
        }), 400

    try:
        prediction = predict_next_price_lstm(prices)
        return jsonify({
            "symbol": symbol,
            "prediction": prediction,
            "status": "success"
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "healthy", "service": "lstm_prediction"}), 200


if __name__ == '__main__':
    # Стартување на порта 5001
    app.run(host='0.0.0.0', port=5001, debug=True)