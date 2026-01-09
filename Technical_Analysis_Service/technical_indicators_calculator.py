# Technical_Analysis_Service/technical_indicators_calculator.py
import pandas as pd
import ta
import numpy as np
from signals_generator import SignalGenerator
from timeframes_resampler import resample_timeframe


def calculate_all_indicators(df_history, symbol):
    """
    Пресметува индикатори, генерира сигнали и пресметува Overall Signal.
    """
    if df_history.empty or len(df_history) < 15:
        return []

    results = []
    signal_gen = SignalGenerator()
    timeframes = {'1d': 'D', '1w': 'W', '1m': 'M'}

    for tf_label, tf_rule in timeframes.items():
        df_resampled = df_history.copy()
        if tf_label != '1d':
            df_resampled = resample_timeframe(df_history, tf_rule)

        if df_resampled.empty or len(df_resampled) < 15:
            continue

        # Пресметки (OHLCV мора да се бројки)
        for col in ['open', 'high', 'low', 'close', 'volume']:
            df_resampled[col] = pd.to_numeric(df_resampled[col], errors='coerce')

        # Технички индикатори
        df_resampled['RSI'] = ta.momentum.rsi(df_resampled['close'], window=14)
        macd_ind = ta.trend.MACD(df_resampled['close'])
        df_resampled['MACD'] = macd_ind.macd()
        df_resampled['MACD_SIGNAL'] = macd_ind.macd_signal()

        df_resampled['Stoch_K'] = ta.momentum.stoch(df_resampled['high'], df_resampled['low'], df_resampled['close'],
                                                    window=14)
        df_resampled['Stoch_D'] = ta.momentum.stoch_signal(df_resampled['high'], df_resampled['low'],
                                                           df_resampled['close'], window=3)
        df_resampled['CCI'] = ta.trend.cci(df_resampled['high'], df_resampled['low'], df_resampled['close'], window=14)

        df_resampled['SMA_7'] = ta.trend.sma_indicator(df_resampled['close'], window=7)
        df_resampled['EMA_14'] = ta.trend.ema_indicator(df_resampled['close'], window=14)
        df_resampled['WMA_14'] = ta.trend.wma_indicator(df_resampled['close'], window=14)

        bb = ta.volatility.BollingerBands(df_resampled['close'])
        df_resampled['BB_High'] = bb.bollinger_hband()
        df_resampled['BB_Low'] = bb.bollinger_lband()

        # ДОДАДЕНО: Volume Moving Average
        df_resampled['Volume_MA_7'] = ta.trend.sma_indicator(df_resampled['volume'], window=7)

        df_resampled = df_resampled.dropna(subset=['RSI', 'MACD'])
        if df_resampled.empty: continue

        latest = df_resampled.iloc[-1]
        analysis_date = df_resampled.index[-1].strftime('%Y-%m-%d')
        current_close = float(latest['close'])

        # Листа на индикатори за сигнали (Вклучен Volume_MA_7)
        indicators_to_process = [
            'RSI', 'MACD', 'Stoch_K', 'Stoch_D', 'CCI',
            'SMA_7', 'EMA_14', 'WMA_14', 'BB_High', 'BB_Low', 'Volume_MA_7'
        ]

        buy_score = 0
        sell_score = 0

        for name in indicators_to_process:
            val = latest.get(name)
            if val is None or np.isnan(val):
                results.append(
                    {'timeframe': tf_label, 'indicator': name, 'value': None, 'signal': 'N/A', 'date': analysis_date})
                continue

            # Повикување на Strategy Pattern
            signal = signal_gen.generate(
                name,
                float(val),
                current_close_price=current_close,
                macd_signal_line=latest.get('MACD_SIGNAL') if name == 'MACD' else None
            )

            results.append({
                'timeframe': tf_label,
                'indicator': name,
                'value': round(float(val), 3),
                'signal': signal,
                'date': analysis_date
            })

            if signal == "BUY":
                buy_score += 1
            elif signal == "SELL":
                sell_score += 1

        # ПРЕСМЕТКА НА OVERALL SIGNAL (Логиката што фалеше)
        overall = "HOLD"
        if buy_score > sell_score:
            overall = "BUY"
        elif sell_score > buy_score:
            overall = "SELL"

        results.append({
            'timeframe': tf_label,
            'indicator': 'Overall_Signal',
            'value': None,
            'signal': overall,
            'date': analysis_date
        })

    return results