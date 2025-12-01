import os
import glob
import time
import pandas as pd
import filters
import config


def clean_history_data():

    print("=== CLEANING OLD DATA ===")

    files = glob.glob(os.path.join(config.DATA_DIR, "*.csv"))

    deleted_count = 0
    for f in files:

        if "filter_1_symbols.csv" in f:
            continue

        try:
            os.remove(f)
            deleted_count += 1
        except Exception as e:
            print(f"Error deleting {f}: {e}")

    print(f"Deleted {deleted_count} history files.\n")


def run_benchmark(worker_count):

    clean_history_data()

    print(f"=== STARTING BENCHMARK WITH {worker_count} WORKERS ===")
    start_time = time.time()

    if os.path.exists(config.FILTER_1_FILE):
        symbols_df = pd.read_csv(config.FILTER_1_FILE)
        raw_symbols = symbols_df['symbol'].tolist()
    else:

        raw_symbols = filters.filter_1_get_crypto_list()
        filters.save_filter_1_output(raw_symbols)

    valid_binance_symbols = filters.get_binance_available_symbols()
    if valid_binance_symbols:
        clean_symbols = [s for s in raw_symbols if s in valid_binance_symbols]
    else:
        clean_symbols = raw_symbols

    tasks = filters.filter_2_check_dates(clean_symbols)

    filters.filter_3_fill_missing(tasks, workers=worker_count)

    end_time = time.time()
    duration = end_time - start_time

    print(f"\n>>> RESULT: {worker_count} Workers finished in {duration:.2f} seconds.\n")
    return duration


if __name__ == "__main__":

    t1 = run_benchmark(25)


    t2 = run_benchmark(30)


   # t3 = run_benchmark(20)

    print("=== FINAL COMPARISON ===")
    print(f"25 Workers: {t1:.2f}s")
    print(f"30 Workers: {t2:.2f}s")

