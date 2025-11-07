# next_candle_predictor.py

import pandas as pd
import numpy as np
import ta

def predict_next_candle(df: pd.DataFrame) -> dict:
    """
    Predict the next candle direction and characteristics for 1-minute trading.
    Optimized for Quotex platform accuracy.
    """
    if len(df) < 20:
        return {
            'direction': 'UNKNOWN',
            'confidence': 0,
            'predicted_type': 'Unknown',
            'entry_signal': 'WAIT',
            'reasoning': 'Insufficient data'
        }
    
    latest = df.iloc[-1]
    prev1 = df.iloc[-2] if len(df) > 1 else latest
    prev2 = df.iloc[-3] if len(df) > 2 else prev1
    prev3 = df.iloc[-4] if len(df) > 3 else prev2
    
    # Calculate momentum indicators
    df['rsi'] = ta.momentum.RSIIndicator(df['close'], window=14).rsi()
    
    # Stochastic Oscillator - handle potential errors with guaranteed creation
    # Initialize with default value first
    df['stoch'] = 50.0  # Default neutral value
    
    try:
        stoch_indicator = ta.momentum.StochasticOscillator(
            df['high'], df['low'], df['close'], window=14, smooth_window=3
        )
        # Try different method names
        if hasattr(stoch_indicator, 'stoch'):
            stoch_values = stoch_indicator.stoch()
            if stoch_values is not None:
                df['stoch'] = stoch_values
        elif hasattr(stoch_indicator, 'stoch_k'):
            stoch_values = stoch_indicator.stoch_k()
            if stoch_values is not None:
                df['stoch'] = stoch_values
        else:
            # Calculate manually if method doesn't exist
            low_14 = df['low'].rolling(window=14).min()
            high_14 = df['high'].rolling(window=14).max()
            df['stoch'] = 100 * ((df['close'] - low_14) / (high_14 - low_14))
        # Fill NaN values with 50 (neutral)
        df['stoch'] = df['stoch'].fillna(50)
    except Exception:
        # Fallback: calculate manually
        try:
            low_14 = df['low'].rolling(window=14).min()
            high_14 = df['high'].rolling(window=14).max()
            stoch_calc = 100 * ((df['close'] - low_14) / (high_14 - low_14))
            df['stoch'] = stoch_calc.fillna(50)
        except Exception:
            # Final fallback: use RSI as proxy for stochastic or keep default
            if 'rsi' in df.columns:
                df['stoch'] = df['rsi'].fillna(50)
            else:
                df['stoch'] = 50.0  # Keep default
    
    # Calculate moving averages for trend (with error handling)
    try:
        df['ema_5'] = ta.trend.EMAIndicator(df['close'], window=5).ema_indicator()
        df['ema_5'] = df['ema_5'].fillna(df['close'])  # Fill NaN with current price
    except Exception:
        df['ema_5'] = df['close'].rolling(window=5).mean().fillna(df['close'])
    
    try:
        df['ema_9'] = ta.trend.EMAIndicator(df['close'], window=9).ema_indicator()
        df['ema_9'] = df['ema_9'].fillna(df['close'])
    except Exception:
        df['ema_9'] = df['close'].rolling(window=9).mean().fillna(df['close'])
    
    try:
        df['sma_20'] = ta.trend.SMAIndicator(df['close'], window=20).sma_indicator()
        df['sma_20'] = df['sma_20'].fillna(df['close'])
    except Exception:
        df['sma_20'] = df['close'].rolling(window=20).mean().fillna(df['close'])
    
    # MACD for momentum
    macd = ta.trend.MACD(df['close'], window_fast=12, window_slow=26, window_sign=9)
    df['macd'] = macd.macd()
    df['macd_signal'] = macd.macd_signal()
    df['macd_diff'] = macd.macd_diff()
    
    # ATR for volatility
    df['atr'] = ta.volatility.AverageTrueRange(
        df['high'], df['low'], df['close'], window=14
    ).average_true_range()
    
    # Bollinger Bands
    bb = ta.volatility.BollingerBands(df['close'], window=20, window_dev=2)
    df['bb_upper'] = bb.bollinger_hband()
    df['bb_lower'] = bb.bollinger_lband()
    df['bb_middle'] = bb.bollinger_mavg()
    
    # Price momentum (rate of change)
    df['roc'] = ta.momentum.ROCIndicator(df['close'], window=5).roc()
    
    # Get latest values (handle NaN and missing keys)
    current_price = latest['close']
    current_rsi = latest.get('rsi', 50) if pd.notna(latest.get('rsi', 50)) else 50
    current_stoch = latest.get('stoch', 50) if pd.notna(latest.get('stoch', 50)) else 50
    current_macd = latest.get('macd', 0) if pd.notna(latest.get('macd', 0)) else 0
    current_macd_signal = latest.get('macd_signal', 0) if pd.notna(latest.get('macd_signal', 0)) else 0
    current_roc = latest.get('roc', 0) if pd.notna(latest.get('roc', 0)) else 0
    current_atr = latest.get('atr', 0) if pd.notna(latest.get('atr', 0)) else 0
    
    # Prediction scoring
    bullish_score = 0
    bearish_score = 0
    reasoning = []
    
    # 1. RSI Momentum (Critical for 1-min)
    if current_rsi < 25:  # Extreme oversold - strong bounce expected
        bullish_score += 5
        reasoning.append(f"RSI {current_rsi:.1f} - Extreme Oversold (Strong BUY)")
    elif current_rsi < 35:
        bullish_score += 3
        reasoning.append(f"RSI {current_rsi:.1f} - Oversold")
    elif current_rsi > 75:  # Extreme overbought - strong drop expected
        bearish_score += 5
        reasoning.append(f"RSI {current_rsi:.1f} - Extreme Overbought (Strong SELL)")
    elif current_rsi > 65:
        bearish_score += 3
        reasoning.append(f"RSI {current_rsi:.1f} - Overbought")
    
    # RSI Divergence detection
    if len(df) >= 10:
        rsi_trend = df['rsi'].tail(5).values
        price_trend = df['close'].tail(5).values
        if (price_trend[-1] < price_trend[0] and rsi_trend[-1] > rsi_trend[0]):  # Bullish divergence
            bullish_score += 4
            reasoning.append("Bullish RSI Divergence Detected")
        elif (price_trend[-1] > price_trend[0] and rsi_trend[-1] < rsi_trend[0]):  # Bearish divergence
            bearish_score += 4
            reasoning.append("Bearish RSI Divergence Detected")
    
    # 2. Stochastic Oscillator (Good for 1-min)
    if current_stoch < 20:
        bullish_score += 2
        reasoning.append(f"Stochastic {current_stoch:.1f} - Oversold")
    elif current_stoch > 80:
        bearish_score += 2
        reasoning.append(f"Stochastic {current_stoch:.1f} - Overbought")
    
    # 3. MACD Momentum - with safe access
    prev1_macd = prev1.get('macd', 0) if pd.notna(prev1.get('macd', 0)) else 0
    prev1_macd_signal = prev1.get('macd_signal', 0) if pd.notna(prev1.get('macd_signal', 0)) else 0
    
    if current_macd > current_macd_signal and prev1_macd <= prev1_macd_signal:
        bullish_score += 4
        reasoning.append("MACD Bullish Crossover (Strong Momentum)")
    elif current_macd < current_macd_signal and prev1_macd >= prev1_macd_signal:
        bearish_score += 4
        reasoning.append("MACD Bearish Crossover (Strong Momentum)")
    elif current_macd > current_macd_signal:
        bullish_score += 1
    else:
        bearish_score += 1
    
    # 4. EMA Alignment (Fast for 1-min) - with safe access
    ema_5_current = latest.get('ema_5', current_price)
    ema_9_current = latest.get('ema_9', current_price)
    sma_20_current = latest.get('sma_20', current_price)
    ema_5_prev = prev1.get('ema_5', current_price)
    ema_9_prev = prev1.get('ema_9', current_price)
    
    if pd.notna(ema_5_current) and pd.notna(ema_9_current) and pd.notna(sma_20_current):
        if ema_5_current > ema_9_current > sma_20_current:
            bullish_score += 3
            reasoning.append("EMA Bullish Alignment (5>9>20)")
        elif ema_5_current < ema_9_current < sma_20_current:
            bearish_score += 3
            reasoning.append("EMA Bearish Alignment (5<9<20)")
    
    # EMA Crossover - with safe access
    if (pd.notna(ema_5_current) and pd.notna(ema_9_current) and 
        pd.notna(ema_5_prev) and pd.notna(ema_9_prev)):
        if ema_5_prev <= ema_9_prev and ema_5_current > ema_9_current:
            bullish_score += 4
            reasoning.append("EMA 5/9 Golden Cross")
        elif ema_5_prev >= ema_9_prev and ema_5_current < ema_9_current:
            bearish_score += 4
            reasoning.append("EMA 5/9 Death Cross")
    
    # 5. Price Position vs Bollinger Bands - with safe access
    bb_upper = latest.get('bb_upper', current_price)
    bb_lower = latest.get('bb_lower', current_price)
    bb_range = bb_upper - bb_lower if (pd.notna(bb_upper) and pd.notna(bb_lower) and bb_upper > bb_lower) else 1
    bb_position = (current_price - bb_lower) / bb_range if bb_range > 0 else 0.5
    
    if bb_position < 0.1:  # Near lower band - bounce expected
        bullish_score += 3
        reasoning.append("Price at Lower Bollinger Band (Bounce Expected)")
    elif bb_position > 0.9:  # Near upper band - pullback expected
        bearish_score += 3
        reasoning.append("Price at Upper Bollinger Band (Pullback Expected)")
    
    # 6. Rate of Change (Momentum)
    if current_roc > 0.2:  # Strong upward momentum
        bullish_score += 2
        reasoning.append(f"Strong Upward Momentum (ROC: {current_roc:.2f}%)")
    elif current_roc < -0.2:  # Strong downward momentum
        bearish_score += 2
        reasoning.append(f"Strong Downward Momentum (ROC: {current_roc:.2f}%)")
    
    # 7. Candle Pattern Analysis (Last 3 candles)
    # Recent candle momentum
    candle1_change = ((latest['close'] - latest['open']) / latest['open']) * 100
    candle2_change = ((prev1['close'] - prev1['open']) / prev1['open']) * 100
    candle3_change = ((prev2['close'] - prev2['open']) / prev2['open']) * 100
    
    # Consecutive same-direction candles
    if candle1_change > 0 and candle2_change > 0 and candle3_change > 0:
        # But check if overextended
        if current_rsi > 70:
            bearish_score += 2
            reasoning.append("3 Consecutive Green Candles but Overbought (Reversal Expected)")
        else:
            bullish_score += 1
    elif candle1_change < 0 and candle2_change < 0 and candle3_change < 0:
        if current_rsi < 30:
            bullish_score += 2
            reasoning.append("3 Consecutive Red Candles but Oversold (Reversal Expected)")
        else:
            bearish_score += 1
    
    # 8. Price Action - Recent High/Low Breakout
    recent_high = df['high'].tail(10).max()
    recent_low = df['low'].tail(10).min()
    
    if current_price > recent_high * 0.999:  # Near recent high
        if current_rsi < 70:  # Not overbought yet
            bullish_score += 2
            reasoning.append("Price Near Recent High (Breakout Potential)")
        else:
            bearish_score += 2
            reasoning.append("Price Near Recent High but Overbought (Reversal Risk)")
    elif current_price < recent_low * 1.001:  # Near recent low
        if current_rsi > 30:  # Not oversold yet
            bearish_score += 2
            reasoning.append("Price Near Recent Low (Breakdown Potential)")
        else:
            bullish_score += 2
            reasoning.append("Price Near Recent Low but Oversold (Bounce Potential)")
    
    # 9. Volatility Analysis (ATR)
    avg_atr = df['atr'].tail(20).mean()
    if current_atr > avg_atr * 1.5:  # High volatility - expect continuation
        if candle1_change > 0:
            bullish_score += 1
        else:
            bearish_score += 1
    
    # 10. Support/Resistance Proximity (from signal engine)
    # This will be enhanced by the main signal engine
    
    # Calculate final prediction
    total_score = bullish_score + bearish_score
    if total_score == 0:
        return {
            'direction': 'NEUTRAL',
            'confidence': 0,
            'predicted_type': 'Doji/Indecision',
            'entry_signal': 'WAIT',
            'reasoning': ['No clear directional bias'],
            'bullish_score': 0,
            'bearish_score': 0
        }
    
    confidence = (abs(bullish_score - bearish_score) / total_score) * 100
    
    if bullish_score > bearish_score:
        direction = 'BULLISH'
        predicted_type = 'Green Candle' if confidence > 60 else 'Likely Green'
        entry_signal = 'BUY' if confidence > 65 else 'WEAK BUY'
    elif bearish_score > bullish_score:
        direction = 'BEARISH'
        predicted_type = 'Red Candle' if confidence > 60 else 'Likely Red'
        entry_signal = 'SELL' if confidence > 65 else 'WEAK SELL'
    else:
        direction = 'NEUTRAL'
        predicted_type = 'Doji/Indecision'
        entry_signal = 'WAIT'
    
    return {
        'direction': direction,
        'confidence': round(confidence, 1),
        'predicted_type': predicted_type,
        'entry_signal': entry_signal,
        'reasoning': reasoning[:5],  # Top 5 reasons
        'bullish_score': bullish_score,
        'bearish_score': bearish_score,
        'predicted_price_range': {
            'high': current_price + (current_atr * 0.8) if direction == 'BULLISH' else current_price + (current_atr * 0.4),
            'low': current_price - (current_atr * 0.4) if direction == 'BULLISH' else current_price - (current_atr * 0.8)
        }
    }

