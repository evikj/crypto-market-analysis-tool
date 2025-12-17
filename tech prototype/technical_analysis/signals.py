def generate_signal(row):
    buy_score = 0
    sell_score = 0

    if row['RSI'] < 30:
        buy_score += 2
    elif row['RSI'] > 70:
        sell_score += 2

    if row['MACD'] > row['MACD_SIGNAL']:
        buy_score += 1
    elif row['MACD'] < row['MACD_SIGNAL']:
        sell_score += 1

    if row['STOCH'] < 20:
        buy_score += 1
    elif row['STOCH'] > 80:
        sell_score += 1

    if row['CCI'] < -100:
        buy_score += 1
    elif row['CCI'] > 100:
        sell_score += 1

    if row['Close'] > row['SMA']:
        buy_score += 1
    elif row['Close'] < row['SMA']:
        sell_score += 1

    if row['EMA'] > row['SMA']:
        buy_score += 1
    elif row['EMA'] < row['SMA']:
        sell_score += 1

    if buy_score > sell_score:
        return "BUY"
    elif sell_score > buy_score:
        return "SELL"
    return "HOLD"