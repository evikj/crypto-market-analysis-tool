import os
import pandas as pd
import time
import filters
import config
from testing_timer import clean_history_data
from database import init_db

def main():
    clean_history_data()
    init_db()
    start_time = time.time()
    #total_start = pd.Timestamp.now()
    print("=== STARTING CRYPTO PIPELINE ===")


    #filter 1
    if os.path.exists(config.FILTER_1_FILE):
        print("[Filter 1] Loading existing symbol list...")
        symbols_df = pd.read_csv(config.FILTER_1_FILE)
        raw_symbols = symbols_df['symbol'].tolist()
    else:
        print("[Filter 1] Fetching new symbol list from CoinGecko...")
        raw_symbols = filters.filter_1_get_crypto_list()
        filters.save_filter_1_output(raw_symbols)

    #validation
    print("[Validation] Checking symbols against Binance...")
    valid_binance_symbols = filters.get_binance_available_symbols()

    if valid_binance_symbols:
        #overlap
        clean_symbols = [s for s in raw_symbols if s in valid_binance_symbols]
        print(f" -> Validated: {len(clean_symbols)} out of {len(raw_symbols)} symbols are tradable.")
    else:
        clean_symbols = raw_symbols
        print(" -> Warning: Validation skipped (Binance API issue).")


    tasks = filters.filter_2_check_dates(clean_symbols)

    #filter 3
    results = filters.filter_3_fill_missing(tasks)


    updated_count = sum(1 for r in results if "Updated" in r or "Created" in r)

    end_time = time.time()
    duration = end_time - start_time

    print(f"\n=== PIPELINE COMPLETE ===")
    print(f"Successfully processed {updated_count} symbols.")
    print(f' {len(results)} symbols')
    print(f"Total Execution Time: {duration:.2f} seconds ({duration/60:.2f} minutes)")


if __name__ == "__main__":
    main()