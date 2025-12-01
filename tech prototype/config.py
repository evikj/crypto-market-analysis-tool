import os

DATA_DIR = 'data'
if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR)

FILTER_1_FILE = os.path.join(DATA_DIR, 'filter_1_symbols.csv')

STABLECOINS = ['USD', 'USDT', 'USDC', 'BUSD', 'DAI', 'USDP']