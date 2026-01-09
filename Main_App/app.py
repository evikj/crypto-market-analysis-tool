from flask import Flask, render_template, url_for, redirect
import pandas as pd
import os
from datetime import datetime
import sqlite3
from database import DB_FILE
from crypto_facade import CryptoAnalyticsFacade
from flask_cors import CORS
app = Flask(__name__)
CORS(app)
#single entry point for all the logic
facade = CryptoAnalyticsFacade()

#configuration paths
DATA_FOLDER = os.path.join(os.path.dirname(__file__), 'data')
SYMBOLS_FILE = os.path.join(DATA_FOLDER, 'filter_1_symbols.csv')


os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0'
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'


@app.route('/')
def dashboard():
    """
        Main dashboard route.
        Uses the facade to load simple summaries for the crypto list.
    """
    all_cryptos = facade.get_dashboard_summaries(SYMBOLS_FILE, limit=20)

    last_updated = datetime.now().strftime('%Y-%m-%d')
    if all_cryptos:
        last_updated = all_cryptos[0]['last_updated']

    return render_template('dashboard.html', cryptos=all_cryptos, last_updated=last_updated)


@app.route('/details/<symbol>')
def crypto_details(symbol):
    """
        Detailed view for a specific cryptocurrency.
        All data (LSTM, Sentiment, On-Chain, Technical) is fetched via the Facade.
    """
    details_data = facade.get_complete_details(symbol.upper())

    if details_data:
        return render_template('details.html', crypto=details_data)

    return "Crypto not found", 404

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
