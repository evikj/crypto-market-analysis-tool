import pandas as pd
from abc import ABC, abstractmethod


#interface
class SignalStrategy(ABC):
    @abstractmethod
    def calculate(self, value, **kwargs):
        pass

#strategies
class RSISignal(SignalStrategy):
    def calculate(self, value, **kwargs):
        if value > 70: return "SELL"
        if value < 30: return "BUY"
        return "HOLD"

class MACDSignal(SignalStrategy):
    def calculate(self, value, **kwargs):
        macd_signal_line = kwargs.get('macd_signal_line')
        if macd_signal_line is not None and not pd.isna(macd_signal_line):
            if value > macd_signal_line: return "BUY"
            if value < macd_signal_line: return "SELL"
        return "HOLD"

class StochasticSignal(SignalStrategy):
    def calculate(self, value, **kwargs):
        if value < 20: return "BUY"
        if value > 80: return "SELL"
        return "HOLD"

class CCISignal(SignalStrategy):
    def calculate(self, value, **kwargs):
        if value < -100: return "BUY"
        if value > 100: return "SELL"
        return "HOLD"

class MovingAverageSignal(SignalStrategy):
    def calculate(self, value, **kwargs):
        close = kwargs.get('current_close_price')
        if close is not None and not pd.isna(close):
            if close > value: return "BUY"
            if close < value: return "SELL"
        return "HOLD"

class BollingerHighSignal(SignalStrategy):
    def calculate(self, value, **kwargs):
        close = kwargs.get('current_close_price')
        if close is not None and not pd.isna(close) and close > value:
            return "SELL"
        return "HOLD"

class BollingerLowSignal(SignalStrategy):
    def calculate(self, value, **kwargs):
        close = kwargs.get('current_close_price')
        if close is not None and not pd.isna(close) and close < value:
            return "BUY"
        return "HOLD"


class SignalGenerator:
    """
    Implements the Strategy pattern to decouple indicator logic from the generator.
    Scalability: new indicators can be added by creating a class and updating the mapping.
    Reusability: multiple indicators (SMA, EMA, WMA) share the same logic classes.
    Efficiency: replaces nested if-else with O(1) dictionary lookups.
    """
    def __init__(self):

        self._strategies = {
            # Logic reuse: Single class handles multiple indicators with identical logic.
            'RSI': RSISignal(),
            'MACD': MACDSignal(),
            'Stoch_K': StochasticSignal(),
            'Stoch_D': StochasticSignal(),
            'CCI': CCISignal(),
            'SMA_7': MovingAverageSignal(),
            'EMA_14': MovingAverageSignal(),
            'WMA_14': MovingAverageSignal(),
            'BB_High': BollingerHighSignal(),
            'BB_Low': BollingerLowSignal()
        }


    def generate(self, indicator_name, value, **kwargs):
        """
        Executes the specific strategy.
        Uses **kwargs to pass only required context (e.g., current price) to the strategy.
        """
        if value is None or pd.isna(value):
            return "N/A"


        # O(1) lookup to find the correct algorithm
        strategy = self._strategies.get(indicator_name)
        if not strategy:
            return "HOLD"

        return strategy.calculate(value, **kwargs)


#testing
if __name__ == "__main__":
    generator = SignalGenerator()

    print(f"RSI 25: {generator.generate('RSI', 25)}")
    print(f"MACD line 10, signal 5: {generator.generate('MACD', 10, macd_signal_line=5)}")
    print(f"Close 105, BB_High 100: {generator.generate('BB_High', 100, current_close_price=105)}")
    print(f"RSI NaN: {generator.generate('RSI', None)}")

