import pandas as pd

def resample_timeframe(df_original, timeframe_rule):
    df = df_original.copy()

    if not isinstance(df.index, pd.DatetimeIndex):
        if 'date' in df.columns:
            df['date'] = pd.to_datetime(df['date'])
            df.set_index('date', inplace=True)
        else:
            raise ValueError("DataFrame мора да има 'date' колона или DatetimeIndex за ресемплирање.")

    resampled_df = df.resample(timeframe_rule).agg({
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last',
        'volume': 'sum'
    }).dropna()

    return resampled_df


if __name__ == "__main__":
    print("--- Testing timeframes_resampler ---")

    dates = pd.to_datetime(pd.date_range(start='2024-01-01', periods=60, freq='D'))
    data = {
        'date': dates,
        'open': range(100, 160),
        'high': range(105, 165),
        'low': range(95, 155),
        'close': range(102, 162),
        'volume': range(1000, 1060)
    }
    test_df = pd.DataFrame(data)

    print("\nOriginal DataFrame (first 5 days):")
    print(test_df.head())


    df_weekly = resample_timeframe(test_df, 'W')
    print("\nWeekly Resampled (first 3 weeks):")
    print(df_weekly.head(3))

    df_monthly = resample_timeframe(test_df, 'M')
    print("\nMonthly Resampled (first 3 months):")
    print(df_monthly.head(3))