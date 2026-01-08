import pandas as pd
import ta
import sqlite3
import os
from datetime import datetime


try:
    from technical_analysis.signals_generator import SignalGenerator
except ImportError:
    from signals_generator import SignalGenerator

try:
    from technical_analysis.timeframes_resampler import resample_timeframe
except ImportError:
    from timeframes_resampler import resample_timeframe




BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_FILE = os.path.join(BASE_DIR, 'data', 'crypto_analysis.db')


def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def calculate_and_store_technical_indicators_for_symbol(symbol):
    conn = None
    try:
        conn = get_db_connection()
        df_history = pd.read_sql_query(
            f"SELECT date, open, high, low, close, volume FROM historical_data WHERE symbol = '{symbol}' ORDER BY date ASC",
            conn)

        df_history['date'] = pd.to_datetime(df_history['date'])
        df_history.set_index('date', inplace=True)

        if df_history.empty or len(df_history) < 15:
            print(f"Нема доволно податоци за {symbol} за техничка анализа (потребни >=15 дена).")
            return False

        all_timeframe_data_for_db = []
        signal_gen = SignalGenerator()
        timeframes = {'1d': 'D', '1w': 'W', '1m': 'M'}

        for tf_label, tf_rule in timeframes.items():
            df_resampled = df_history.copy()
            if tf_label != '1d':
                df_resampled = resample_timeframe(df_history, tf_rule)

            required_ta_cols = ['open', 'high', 'low', 'close', 'volume']
            if not all(col in df_resampled.columns for col in required_ta_cols):
                print(f"Недостасуваат потребни колони за ТА во timeframe {tf_label} за {symbol}.")
                continue

            if df_resampled.empty or len(df_resampled) <15:
                print(f"Нема доволно податоци за {symbol} во timeframe {tf_label} по ресемплирање.")
                continue

            df_resampled['RSI'] = ta.momentum.rsi(df_resampled['close'], window=14)
            macd_ind = ta.trend.MACD(df_resampled['close'])
            df_resampled['MACD'] = macd_ind.macd()
            df_resampled['MACD_SIGNAL'] = macd_ind.macd_signal()

            df_resampled['Stoch_K'] = ta.momentum.stoch(df_resampled['high'], df_resampled['low'],
                                                        df_resampled['close'], window=14)
            df_resampled['Stoch_D'] = ta.momentum.stoch_signal(df_resampled['high'], df_resampled['low'],
                                                               df_resampled['close'], window=3)
            df_resampled['CCI'] = ta.trend.cci(df_resampled['high'], df_resampled['low'], df_resampled['close'],
                                               window=14)

            df_resampled['SMA_7'] = ta.trend.sma_indicator(df_resampled['close'], window=7)
            df_resampled['EMA_14'] = ta.trend.ema_indicator(df_resampled['close'], window=14)
            df_resampled['WMA_14'] = ta.trend.wma_indicator(df_resampled['close'], window=14)
            bb = ta.volatility.BollingerBands(df_resampled['close'])
            df_resampled['BB_High'] = bb.bollinger_hband()
            df_resampled['BB_Low'] = bb.bollinger_lband()
            df_resampled['Volume_MA_7'] = ta.trend.sma_indicator(df_resampled['volume'], window=7)

            df_resampled = df_resampled.apply(pd.to_numeric, errors='coerce')

            selected_indicators_names_for_dropna = [
                'RSI', 'MACD', 'MACD_SIGNAL', 'Stoch_K', 'Stoch_D', 'CCI',
                'SMA_7', 'EMA_14', 'WMA_14', 'BB_High', 'BB_Low', 'Volume_MA_7'
            ]
            df_resampled = df_resampled.dropna(subset=['close'])

            if df_resampled.empty:
                print(
                    f"Нема валидни податоци за индикатори за {symbol} во timeframe {tf_label} по пресметка и чистење.")
                return False

            latest_indicators = df_resampled.iloc[-1].to_dict()
            analysis_date = df_resampled.index[-1].strftime('%Y-%m-%d')
            current_close = latest_indicators.get('close')

            selected_indicators_names = [
                'RSI', 'MACD', 'Stoch_K', 'Stoch_D', 'CCI',
                'SMA_7', 'EMA_14', 'WMA_14', 'BB_High', 'BB_Low', 'Volume_MA_7'
            ]

            buy_score = 0
            sell_score = 0

            for ind_name in selected_indicators_names:
                ind_value = latest_indicators.get(ind_name)
                macd_signal_val = latest_indicators.get('MACD_SIGNAL') if ind_name == 'MACD' else None

                if ind_value is not None and not pd.isna(ind_value):
                    try:
                        signal = signal_gen.generate(
                            ind_name,
                            float(ind_value),
                            current_close_price=current_close,
                            macd_signal_line=macd_signal_val
                        )
                        val_to_save = round(float(ind_value), 3)
                    except Exception as e:
                        print(f"Error generating signal for {ind_name}: {e}")
                        signal = "HOLD"
                        val_to_save = None
                else:
                    signal = "HOLD"
                    val_to_save = None

                all_timeframe_data_for_db.append({
                    'symbol': symbol,
                    'date': analysis_date,
                    'timeframe': tf_label,
                    'indicator_name': ind_name,
                    'value': val_to_save,
                    'signal': signal
                })

                if signal == "BUY":
                    buy_score += 1
                elif signal == "SELL":
                    sell_score += 1


            overall_signal = "HOLD"
            if buy_score > sell_score:
                overall_signal = "BUY"
            elif sell_score > buy_score:
                overall_signal = "SELL"

            all_timeframe_data_for_db.append({
                'symbol': symbol,
                'date': analysis_date,
                'timeframe': tf_label,
                'indicator_name': 'Overall_Signal',
                'value': None,
                'signal': overall_signal
            })

        if all_timeframe_data_for_db:
            cursor = conn.cursor()
            for item in all_timeframe_data_for_db:
                cursor.execute("""
                            INSERT OR REPLACE INTO technical_indicators 
                            (symbol, date, timeframe, indicator_name, value, signal)
                            VALUES (?, ?, ?, ?, ?, ?)
                        """, (
                    item['symbol'],
                    item['date'],
                    item['timeframe'],
                    item['indicator_name'],
                    item['value'],
                    item['signal']
                ))
            conn.commit()
            print(f"Техничка анализа за {symbol} успешно ажурирана во DB (Insert/Replace).")
            return True
        else:
            return False

    except sqlite3.Error as e:
        print(f"Database error during technical analysis for {symbol}: {e}")
        return False
    except Exception as e:
        print(f"General error during technical analysis for {symbol}: {e}")
        return False
    finally:
        if conn:
            conn.close()


def get_overall_signal_for_timeframe(symbol, timeframe, analysis_date):
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """SELECT indicator_name, signal FROM technical_indicators 
               WHERE symbol = ? AND date = ? AND timeframe = ?""",
            (symbol, analysis_date, timeframe)
        )
        indicator_signals = cursor.fetchall()

        if not indicator_signals:
            return "N/A"

        buy_score = 0
        sell_score = 0

        for row in indicator_signals:
            signal = row['signal']
            if signal == "BUY":
                buy_score += 1
            elif signal == "SELL":
                sell_score += 1

        if buy_score > sell_score:
            return "BUY"
        elif sell_score > buy_score:
            return "SELL"
        return "HOLD"

    except sqlite3.Error as e:
        print(f"Database error fetching overall signal for {symbol} {timeframe}: {e}")
        return "Error"
    except Exception as e:
        print(f"General error getting overall signal for {symbol} {timeframe}: {e}")
        return "Error"
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    print("--- Technical Analysis Example ---")
    if not os.path.exists(DB_FILE):
        print(f"Базата на податоци не постои на {DB_FILE}. Ве молиме извршете database.py и main.py прво.")
        exit()

    test_symbol = 'BTCUSDT'
    success = calculate_and_store_technical_indicators_for_symbol(test_symbol)
    if success:
        print(f"Technical analysis for {test_symbol} completed and stored.")
        conn = get_db_connection()
        df_ta = pd.read_sql_query(
            f"SELECT * FROM technical_indicators WHERE symbol = '{test_symbol}' ORDER BY date DESC, timeframe", conn)
        print("\nLatest Technical Indicators from DB:")
        print(df_ta)
        conn.close()
    else:
        print(f"Technical analysis for {test_symbol} failed.")
    today_str = datetime.now().strftime('%Y-%m-%d')
    print(f"Signal for today ({today_str}):")
    print(get_overall_signal_for_timeframe(test_symbol, "1d", today_str))