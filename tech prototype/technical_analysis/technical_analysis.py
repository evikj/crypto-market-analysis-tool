import pandas as pd
import ta

def apply_indicators(df):
    df = df.copy()

    #OSCILLATORS
    df['RSI'] = ta.momentum.RSIIndicator(df['Close']).rsi()

    macd = ta.trend.MACD(df['Close'])
    df['MACD'] = macd.macd()
    df['MACD_SIGNAL'] = macd.macd_signal()

    df['STOCH'] = ta.momentum.StochasticOscillator(
        df['High'], df['Low'], df['Close']
    ).stoch()

    df['ADX'] = ta.trend.ADXIndicator(
        df['High'], df['Low'], df['Close']
    ).adx()

    df['CCI'] = ta.trend.CCIIndicator(
        df['High'], df['Low'], df['Close']
    ).cci()

    #MOVING AVERAGES
    df['SMA'] = ta.trend.SMAIndicator(df['Close']).sma_indicator()
    df['EMA'] = ta.trend.EMAIndicator(df['Close']).ema_indicator()
    df['WMA'] = ta.trend.WMAIndicator(df['Close']).wma()

    bb = ta.volatility.BollingerBands(df['Close'])
    df['BB_UPPER'] = bb.bollinger_hband()
    df['BB_LOWER'] = bb.bollinger_lband()

    df['VOL_MA'] = ta.trend.SMAIndicator(df['Volume']).sma_indicator()

    return df
