import pandas as pd

def resample_timeframe(df, timeframe):
    df['Date'] = pd.to_datetime(df['Date'])
    df.set_index('Date', inplace=True)

    rule = {
        '1D': 'D',
        '1W': 'W',
        '1M': 'M'
    }[timeframe]

    return df.resample(rule).agg({
        'Open': 'first',
        'High': 'max',
        'Low': 'min',
        'Close': 'last',
        'Volume': 'sum'
    }).dropna()
