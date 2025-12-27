import requests
import random
import sqlite3
import os
from datetime import datetime, timedelta
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_FILE = os.path.join(BASE_DIR, 'data', 'crypto_analysis.db')


def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


# НОВА ФУНКЦИЈА: Запишување на On-Chain метрики во широк формат во DB
def _insert_onchain_data(symbol, date, data_dict):
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # SQL INSERT OR REPLACE за широка табела
        cursor.execute('''
            INSERT OR REPLACE INTO on_chain_metrics (
                symbol, date, active_addresses, transaction_count, hash_rate_thps, whale_count, nvt_ratio, tvl
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            symbol,
            date,
            data_dict.get('active_addresses'),
            data_dict.get('transaction_count'),
            data_dict.get('hash_rate_thps'),
            data_dict.get('whale_count'),
            data_dict.get('nvt_ratio'),
            data_dict.get('tvl')
        ))
        conn.commit()
    except sqlite3.Error as e:
        print(f"Database error inserting on-chain data for {symbol} on {date}: {e}")
    finally:
        if conn:
            conn.close()


def get_real_bitcoin_data():
    metrics = {}
    try:
        r_addr = requests.get("https://api.blockchain.info/charts/n-unique-addresses?timespan=1days&format=json",
                              timeout=3)
        if r_addr.status_code == 200:
            data = r_addr.json()
            metrics['active_addresses'] = int(data['values'][-1]['y'])

        r_tx = requests.get("https://api.blockchain.info/charts/n-transactions?timespan=1days&format=json", timeout=3)
        if r_tx.status_code == 200:
            data = r_tx.json()
            metrics['transaction_count'] = int(data['values'][-1]['y'])

        r_hash = requests.get("https://api.blockchain.info/charts/hash-rate?timespan=1days&format=json", timeout=3)
        if r_hash.status_code == 200:
            data = r_hash.json()
            metrics['hash_rate_thps'] = data['values'][-1]['y'] / 1000000

    except Exception as e:
        print(f"Error fetching real BTC On-Chain data: {e}. Returning None.")
        return None

    return metrics


def get_on_chain_metrics(symbol):
    sym = symbol.upper()
    current_date_str = datetime.now().strftime('%Y-%m-%d')
    on_chain_data_raw = {}  # За чување на сурови нумерички вредности
    on_chain_data_display = {}  # За форматирани вредности за UI

    # --- Читање од база (широк формат) ---
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """SELECT active_addresses, transaction_count, hash_rate_thps, whale_count, nvt_ratio, tvl 
               FROM on_chain_metrics WHERE symbol = ? AND date = ?""",
            (symbol, current_date_str)
        )
        saved_metrics_row = cursor.fetchone()

        if saved_metrics_row:  # Ако има записи во DB
            on_chain_data_raw = dict(saved_metrics_row)
        else:  # Ако нема во база, тогаш fetch/simulate и зачувај
            if sym == 'BTCUSDT':
                real_data = get_real_bitcoin_data()
                if real_data:
                    on_chain_data_raw = {
                        'active_addresses': real_data.get('active_addresses'),
                        'transaction_count': real_data.get('transaction_count'),
                        'hash_rate_thps': real_data.get('hash_rate_thps'),
                        'whale_count': random.randint(50, 150),
                        'nvt_ratio': round(random.uniform(10.5, 65.0), 2),
                        'tvl': random.uniform(500_000_000, 1_000_000_000)
                    }
                else:  # Fallback на симулирани ако API не работи
                    print(f"Real BTC On-Chain data fetch failed, using simulated data for {symbol}.")
                    on_chain_data_raw = {
                        'active_addresses': random.randint(800000, 1000000),
                        'transaction_count': random.randint(300000, 500000),
                        'hash_rate_thps': random.uniform(500000, 800000),
                        'whale_count': random.randint(50, 150),
                        'nvt_ratio': round(random.uniform(10.5, 65.0), 2),
                        'tvl': random.uniform(500_000_000, 1_000_000_000)
                    }
            elif sym == 'ETHUSDT':
                on_chain_data_raw = {
                    'active_addresses': random.randint(400000, 600000),
                    'transaction_count': random.randint(900000, 1200000),
                    'hash_rate_thps': 0,  # ETH е PoS, hash_rate не е релевантен
                    'whale_count': random.randint(20, 80),
                    'nvt_ratio': round(random.uniform(5.0, 30.0), 2),
                    'tvl': random.uniform(200_000_000, 800_000_000)
                }
            else:  # За сите други симболи, користи целосна симулација
                on_chain_data_raw = {
                    'active_addresses': random.randint(10000, 100000),
                    'transaction_count': random.randint(5000, 50000),
                    'hash_rate_thps': random.uniform(10, 500),
                    'whale_count': random.randint(0, 10),
                    'nvt_ratio': round(random.uniform(1.0, 20.0), 2),
                    'tvl': random.uniform(10_000_000, 100_000_000)
                }

            # --- Зачувување во база (широк формат) ---
            _insert_onchain_data(symbol, current_date_str, on_chain_data_raw)
            # --- Крај на зачувување ---

    except sqlite3.Error as e:
        print(f"Database error reading/fetching on-chain data for {symbol}: {e}")
    finally:
        if conn:
            conn.close()

    # --- Форматирање на податоците за приказ ---
    # Convert raw numerical values to formatted strings for display
    on_chain_data_display[
        'Active Addresses'] = f"{int(on_chain_data_raw.get('active_addresses', 0)):,}" if on_chain_data_raw.get(
        'active_addresses') is not None else "N/A"
    on_chain_data_display[
        'Transaction Count'] = f"{int(on_chain_data_raw.get('transaction_count', 0)):,}" if on_chain_data_raw.get(
        'transaction_count') is not None else "N/A"

    hash_rate_val = on_chain_data_raw.get('hash_rate_thps')
    if hash_rate_val is not None:
        if hash_rate_val >= 1000000:
            on_chain_data_display['Hash Rate'] = f"{hash_rate_val / 1000000:.2f} EH/s"
        else:
            on_chain_data_display['Hash Rate'] = f"{hash_rate_val:.2f} TH/s"
    elif sym == 'ETHUSDT':  # ETH is PoS
        on_chain_data_display['Hash Rate'] = "N/A (PoS)"
    else:
        on_chain_data_display['Hash Rate'] = "N/A"

    on_chain_data_display['Whale Count'] = f"{int(on_chain_data_raw.get('whale_count', 0)):,}" if on_chain_data_raw.get(
        'whale_count') is not None else "N/A"
    on_chain_data_display['NVT Ratio'] = f"{float(on_chain_data_raw.get('nvt_ratio', 0)):.2f}" if on_chain_data_raw.get(
        'nvt_ratio') is not None else "N/A"
    on_chain_data_display['TVL (USD)'] = f"${float(on_chain_data_raw.get('tvl', 0)):,.2f}" if on_chain_data_raw.get(
        'tvl') is not None else "N/A"

    return on_chain_data_display


if __name__ == "__main__":
    if not os.path.exists(DB_FILE):
        print(f"Базата на податоци не постои на {DB_FILE}. Ве молиме извршете database.py и main.py прво.")
        exit()

    print("\n--- On-Chain Metrics Example (BTCUSDT) ---")
    test_symbol_btc = 'BTCUSDT'
    on_chain_btc_data = get_on_chain_metrics(test_symbol_btc)
    print(f"On-Chain Data for {test_symbol_btc}:")
    for metric, value in on_chain_btc_data.items():
        print(f"- {metric}: {value}")
    print("--- End On-Chain Metrics Example ---")

    print("\n--- On-Chain Metrics Example (ETHUSDT) ---")
    test_symbol_eth = 'ETHUSDT'
    on_chain_eth_data = get_on_chain_metrics(test_symbol_eth)
    print(f"On-Chain Data for {test_symbol_eth}:")
    for metric, value in on_chain_eth_data.items():
        print(f"- {metric}: {value}")
    print("--- End On-Chain Metrics Example ---")

    print("\n--- On-Chain Metrics Example (XRPUSDT) ---")
    test_symbol_xrp = 'XRPUSDT'
    on_chain_xrp_data = get_on_chain_metrics(test_symbol_xrp)
    print(f"On-Chain Data for {test_symbol_xrp}:")
    for metric, value in on_chain_xrp_data.items():
        print(f"- {metric}: {value}")
    print("--- End On-Chain Metrics Example ---")