import os
import time
import requests
import pandas as pd
from datetime import datetime,timedelta
import concurrent.futures
import config


#helper functions

def get_binance_available_symbols():
    url = "https://api.binance.com/api/v3/exchangeInfo"
    try:
        response = requests.get(url)
        if response.status_code == 200:
            data = response.json()
            available_symbols = {
                s['symbol'] for s in data['symbols']
                if s['status'] == 'TRADING'
            }
            return available_symbols
    except Exception as e:
        print(f"Error fetching exchange info: {e}")
        return set()
    return set()

def get_binance_data(symbol, start_time_ms):
    url = "https://api.binance.com/api/v3/klines"
    params = {
        'symbol': symbol,
        'interval': '1d',
        'startTime': start_time_ms,
        'limit': 1000
    }
    try:
        response = requests.get(url, params=params, timeout=10)
        if response.status_code == 200:
            return response.json()
        else:
            return []
    except Exception as e:
        print(f"Exception fetching {symbol}: {e}")
        return []

# creating the list
def filter_1_get_crypto_list():

    print("Start Filter 1: Fetching top 1000 coins...")

    all_coins = []
    stablecoins = config.STABLECOINS

    for page in range(1, 5):  # top 1000
        try:
            url = f"https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=250&page={page}"
            response = requests.get(url)

            if response.status_code == 200:
                data = response.json()

                for coin in data:
                    symbol = coin['symbol'].upper()

                    #filtering
                    if symbol in stablecoins:
                        continue

                    #liquidity
                    volume = coin.get('total_volume') or 0
                    if volume > 10000:
                        pair_symbol = symbol + "USDT"
                        all_coins.append(pair_symbol)
            else:
                print(f"Error on page {page}: {response.status_code}")

            time.sleep(1.0) #za api block

        except Exception as e:
            print(f"Error occurred on page {page}: {e}")

    print(f"Found {len(all_coins)} valid candidates.")
    return all_coins


def save_filter_1_output(crypto_list):
    #saving in csv file defined in config
    df = pd.DataFrame(crypto_list, columns=['symbol'])

    if not os.path.exists(config.DATA_DIR):
        os.makedirs(config.DATA_DIR)

    df.to_csv(config.FILTER_1_FILE, index=False)
    print(f"Successfully saved {len(crypto_list)} symbols to {config.FILTER_1_FILE}")


#filter 2 inspector
def check_last_date(symbol):
    file_path = os.path.join(config.DATA_DIR, f"{symbol}.csv")
    last_date = None

    if os.path.exists(file_path):
        try:
            df = pd.read_csv(file_path)
            if not df.empty:
                last_date_str = df['Date'].max()
                last_date = pd.to_datetime(last_date_str)
        except:
            pass  #if corrupt starting again

    return {'symbol': symbol, 'last_date': last_date}


def filter_2_check_dates(symbol_list):
    print(f"Start Filter 2: Checking status for {len(symbol_list)} symbols...")

    with concurrent.futures.ThreadPoolExecutor(max_workers=50) as executor: #local check
        tasks = list(executor.map(check_last_date, symbol_list))

    print("Filter 2 Check Complete.")
    return tasks

# filter 3 downloader

def download_missing_data(task):
    symbol = task['symbol']
    last_date = task['last_date']

    if last_date is None:
        start_date = datetime.now() - timedelta(days=365 * 10)
        mode = 'w'  #write
    else:
        start_date = last_date + timedelta(days=1) #start at next day
        mode = 'a'  #append

        if start_date > datetime.now():
            return f"{symbol}: Already up to date."

    start_ts = int(start_date.timestamp() * 1000)
    file_path = os.path.join(config.DATA_DIR, f"{symbol}.csv")

    all_data = []
    current_ts = start_ts

    #pagination
    while True:
        data = get_binance_data(symbol, current_ts)
        if not data: break

        all_data.extend(data)
        last_entry_ts = data[-1][6]  #close time
        current_ts = last_entry_ts + 1

        if len(data) < 1000: break
        time.sleep(0.1)  #rate limit

    if all_data:
        cols = ['Open Time', 'Open', 'High', 'Low', 'Close', 'Volume', 'CT', 'QAV', 'NT', 'TBB', 'TBQ', 'I']
        df = pd.DataFrame(all_data, columns=cols)

        num_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
        df[num_cols] = df[num_cols].apply(pd.to_numeric, errors='coerce')
        df['Date'] = pd.to_datetime(df['Open Time'], unit='ms').dt.strftime('%Y-%m-%d')

        final_df = df[['Date', 'Open', 'High', 'Low', 'Close', 'Volume']]
        write_header = True if mode == 'w' else False
        final_df.to_csv(file_path, mode=mode, index=False, header=write_header)

        return f"{symbol}: {'Updated' if mode == 'a' else 'Created'} {len(final_df)} records."

    return f"{symbol}: No new data."


def filter_3_fill_missing(tasks, workers=25):
    print(f"Start Filter 3: Downloading missing data for {len(tasks)} symbols...")
    start_time = time.time()

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        results = list(executor.map(download_missing_data, tasks))

    print(f"Filter 3 Finished in {time.time() - start_time:.2f}s")
    return results
