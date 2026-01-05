import pandas as pd


def generate_signal(indicator_name, value, current_close_price=None, macd_signal_line=None):
    if value is None or pd.isna(value):
        return "N/A"

    if indicator_name == 'RSI':
        if value > 70: return "SELL"
        if value < 30: return "BUY"

    if indicator_name == 'MACD':
        if macd_signal_line is not None and not pd.isna(macd_signal_line):
            if value > macd_signal_line: return "BUY"
            if value < macd_signal_line: return "SELL"
        return "HOLD"

    if indicator_name in ['Stoch_K', 'Stoch_D']:
        if value < 20: return "BUY"
        if value > 80: return "SELL"

    if indicator_name == 'CCI':
        if value < -100: return "BUY"
        if value > 100: return "SELL"

    if indicator_name in ['SMA_7', 'EMA_14', 'WMA_14'] and current_close_price is not None and not pd.isna(
            current_close_price):
        if current_close_price > value: return "BUY"
        if current_close_price < value: return "SELL"

    if indicator_name == 'BB_High' and current_close_price is not None and not pd.isna(current_close_price):
        if current_close_price > value: return "SELL"
    if indicator_name == 'BB_Low' and current_close_price is not None and not pd.isna(current_close_price):
        if current_close_price < value: return "BUY"

    return "HOLD"


if __name__ == "__main__":
    print("--- Testing generate_signal ---")
    print(f"RSI 25: {generate_signal('RSI', 25)}")
    print(f"RSI 75: {generate_signal('RSI', 75)}")
    print(f"MACD line 10, signal 5: {generate_signal('MACD', 10, macd_signal_line=5)}")
    print(f"MACD line 5, signal 10: {generate_signal('MACD', 5, macd_signal_line=10)}")
    print(f"Close 100, SMA 90: {generate_signal('SMA_7', 90, 100)}")
    print(f"Close 105, BB_High 100: {generate_signal('BB_High', 100, 105)}")
    print(f"Close 90, BB_Low 100: {generate_signal('BB_Low', 100, 90)}")
    print(f"CCI -120: {generate_signal('CCI', -120)}")
    print(f"RSI NaN: {generate_signal('RSI', None)}")