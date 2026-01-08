import sqlite3
import os

DB_FILE = os.path.join(os.path.dirname(__file__), 'data', 'crypto_analysis.db')


def init_db():
    if not os.path.exists(os.path.dirname(DB_FILE)):
        os.makedirs(os.path.dirname(DB_FILE))

    conn = None
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS historical_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                date TEXT NOT NULL,
                open REAL,
                high REAL,
                low REAL,
                close REAL,
                volume REAL,
                UNIQUE(symbol, date)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sentiment_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                date TEXT NOT NULL,
                source TEXT,
                sentiment_score REAL,
                sentiment_label TEXT,
                raw_text TEXT,
                UNIQUE(symbol, date, source)
            )
        ''')

        cursor.execute('''
                    CREATE TABLE IF NOT EXISTS on_chain_metrics (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        symbol TEXT NOT NULL,
                        date TEXT NOT NULL,
                        active_addresses REAL,     
                        transaction_count REAL,     
                        hash_rate_thps REAL,        
                        whale_count REAL,          
                        nvt_ratio REAL,             
                        tvl REAL,                
                        UNIQUE(symbol, date)
                    )
                ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS lstm_predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                date TEXT NOT NULL,
                predicted_price REAL,
                rmse REAL,
                mape REAL,
                r2_score REAL,
                UNIQUE(symbol, date)
            )
        ''')

        cursor.execute('''
                    CREATE TABLE IF NOT EXISTS technical_indicators (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        symbol TEXT NOT NULL,
                        date TEXT NOT NULL,
                        timeframe TEXT NOT NULL,  -- '1d', '1w', '1m'
                        indicator_name TEXT NOT NULL, -- RSI, MACD, SMA_7, итн.
                        value REAL,
                        signal TEXT,              -- BUY/SELL/HOLD за тој индикатор
                        UNIQUE(symbol, date, timeframe, indicator_name)
                    )
                ''')

        conn.commit()
        print("Database tables created/checked successfully.")

    except sqlite3.Error as e:
        print(f"Database error: {e}")
    finally:
        if conn:
            conn.close()


if __name__ == "__main__":
    init_db()