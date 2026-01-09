# Technical_Analysis_Service/main.py
from flask import Flask, request, jsonify
import pandas as pd
from technical_indicators_calculator import calculate_all_indicators
from flask_cors import CORS
app = Flask(__name__)
CORS(app)
@app.route('/analyze', methods=['POST'])
def analyze():
    data = request.get_json()
    symbol = data.get('symbol')
    history = data.get('history') # Ова е листа од речници со OHLCV податоци

    if not history:
        return jsonify({"error": "Нема историски податоци"}), 400

    # Претвори ги податоците назад во DataFrame
    df = pd.DataFrame(history)
    df['date'] = pd.to_datetime(df['date'])
    df.set_index('date', inplace=True)

    try:
        results = calculate_all_indicators(df, symbol)
        return jsonify({
            "symbol": symbol,
            "analysis": results,
            "status": "success"
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5002, debug=True)