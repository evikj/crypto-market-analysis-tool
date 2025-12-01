from flask import Flask, render_template, url_for, redirect
import pandas as pd
import os
from datetime import datetime

app = Flask(__name__)

DATA_FOLDER = os.path.join(os.path.dirname(__file__), 'data')
SYMBOLS_FILE = os.path.join(DATA_FOLDER, 'filter_1_symbols.csv')

def load_dashboard_data_simple(limit=None):
    crypto_summaries = []
    if os.path.exists(SYMBOLS_FILE):
        try:
            symbols_df = pd.read_csv(SYMBOLS_FILE)
            symbols = symbols_df['symbol'].tolist()

            if limit:
                symbols = symbols[:limit]

            for symbol in symbols:
                file_path = os.path.join(DATA_FOLDER, f"{symbol}.csv")
                if os.path.exists(file_path):
                    try:
                        df = pd.read_csv(file_path)
                        if not df.empty:
                            latest_data = df.iloc[-1]

                            crypto_summaries.append({
                                'symbol': symbol,
                                'price': f"${latest_data['Close']:.2f}",
                                'trend': "N/A",
                                'signal': "N/A",
                                'last_updated': latest_data['Date']
                            })
                    except Exception as e:
                        print(f"Error loading data for {symbol}: {e}")
        except Exception as e:
            print(f"Error loading symbols from {SYMBOLS_FILE}: {e}")
    return crypto_summaries

def load_crypto_full_history_for_display(symbol):

    file_path = os.path.join(DATA_FOLDER, f"{symbol}.csv")
    if os.path.exists(file_path):
        try:
            df = pd.read_csv(file_path)
            if not df.empty:

                display_cols = ['Date', 'Open', 'High', 'Low', 'Close', 'Volume']
                available_cols = [col for col in display_cols if col in df.columns]

                history_for_display = df[available_cols].tail(10).to_dict(orient='records')

                latest_data = df.iloc[-1]

                return {
                    'symbol': symbol,
                    'price': f"${latest_data['Close']:.2f}",
                    'last_updated': latest_data['Date'],
                    'full_history': history_for_display
                }
        except Exception as e:
            print(f"Error reading historical data for {symbol}: {e}")
    return None

@app.route('/')
def dashboard():
    all_cryptos = load_dashboard_data_simple(limit=20)

    last_updated_display = datetime.now().strftime('%d.%m.%Y')
    if all_cryptos and 'last_updated' in all_cryptos[0]:
        last_updated_display = all_cryptos[0]['last_updated']

    return render_template('dashboard.html', cryptos=all_cryptos, last_updated=last_updated_display)

@app.route('/details/<symbol>')
def crypto_details(symbol):
    details_data = load_crypto_full_history_for_display(symbol.upper())
    if details_data:
        return render_template('details.html', crypto=details_data)
    return "Crypto not found", 404

if __name__ == '__main__':
    app.run(debug=True)