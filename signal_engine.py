# signal_engine.py

import ta
import pandas as pd
from support_resistance import find_support_resistance_levels, get_nearest_levels
from candlestick_patterns import detect_patterns
from next_candle_predictor import predict_next_candle

def get_signal(df: pd.DataFrame) -> tuple:
    """
    Enhanced signal engine with multiple indicators for higher accuracy.
    Uses RSI, EMA crossovers, MACD, and trend confirmation.
    """
    if df is None or len(df) < 50:
        return ("⚠️ Insufficient data for signal generation.", [], [], [], None, None, None)
    
    # Calculate multiple indicators
    df['rsi'] = ta.momentum.RSIIndicator(df['close'], window=14).rsi()
    df['ema_9'] = ta.trend.EMAIndicator(df['close'], window=9).ema_indicator()
    df['ema_21'] = ta.trend.EMAIndicator(df['close'], window=21).ema_indicator()
    df['ema_50'] = ta.trend.EMAIndicator(df['close'], window=50).ema_indicator()
    
    # MACD
    macd = ta.trend.MACD(df['close'])
    df['macd'] = macd.macd()
    df['macd_signal'] = macd.macd_signal()
    df['macd_diff'] = macd.macd_diff()
    
    # Bollinger Bands for volatility
    bollinger = ta.volatility.BollingerBands(df['close'], window=20, window_dev=2)
    df['bb_upper'] = bollinger.bollinger_hband()
    df['bb_lower'] = bollinger.bollinger_lband()
    df['bb_middle'] = bollinger.bollinger_mavg()
    
    # ATR for volatility
    df['atr'] = ta.volatility.AverageTrueRange(
        df['high'], df['low'], df['close'], window=14
    ).average_true_range()
    
    # Get latest and previous candles for confirmation
    latest = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else latest
    
    # Signal strength counter
    buy_signals = 0
    sell_signals = 0
    signal_details = []
    
    # 1. RSI Analysis (more conservative thresholds)
    if latest['rsi'] < 30:  # Extreme oversold
        buy_signals += 3
        signal_details.append(f"RSI: {latest['rsi']:.2f} (Extreme Oversold)")
    elif latest['rsi'] < 35:  # Oversold but not extreme
        buy_signals += 2
        signal_details.append(f"RSI: {latest['rsi']:.2f} (Oversold)")
    elif latest['rsi'] > 70:  # Extreme overbought
        sell_signals += 3
        signal_details.append(f"RSI: {latest['rsi']:.2f} (Extreme Overbought)")
    elif latest['rsi'] > 65:  # Overbought but not extreme
        sell_signals += 2
        signal_details.append(f"RSI: {latest['rsi']:.2f} (Overbought)")
    
    # 2. EMA Crossover Analysis
    if latest['ema_9'] > latest['ema_21'] > latest['ema_50']:
        buy_signals += 2
        signal_details.append("EMA Bullish Alignment (9>21>50)")
    elif latest['ema_9'] < latest['ema_21'] < latest['ema_50']:
        sell_signals += 2
        signal_details.append("EMA Bearish Alignment (9<21<50)")
    
    # EMA Crossover confirmation
    if prev['ema_9'] <= prev['ema_21'] and latest['ema_9'] > latest['ema_21']:
        buy_signals += 3
        signal_details.append("EMA 9/21 Golden Cross")
    elif prev['ema_9'] >= prev['ema_21'] and latest['ema_9'] < latest['ema_21']:
        sell_signals += 3
        signal_details.append("EMA 9/21 Death Cross")
    
    # Price vs EMA
    if latest['close'] > latest['ema_21']:
        buy_signals += 1
    else:
        sell_signals += 1
    
    # 3. MACD Analysis
    if latest['macd'] > latest['macd_signal'] and prev['macd'] <= prev['macd_signal']:
        buy_signals += 2
        signal_details.append("MACD Bullish Crossover")
    elif latest['macd'] < latest['macd_signal'] and prev['macd'] >= prev['macd_signal']:
        sell_signals += 2
        signal_details.append("MACD Bearish Crossover")
    
    if latest['macd_diff'] > 0:
        buy_signals += 1
    else:
        sell_signals += 1
    
    # 4. Bollinger Bands Analysis
    if latest['close'] < latest['bb_lower']:
        buy_signals += 2
        signal_details.append("Price below Lower Bollinger Band")
    elif latest['close'] > latest['bb_upper']:
        sell_signals += 2
        signal_details.append("Price above Upper Bollinger Band")
    
    # 5. Trend Strength (using ATR)
    price_change = ((latest['close'] - prev['close']) / prev['close']) * 100
    if abs(price_change) > 0.1:  # Significant move
        if price_change > 0:
            buy_signals += 1
        else:
            sell_signals += 1
    
    # 6. Support/Resistance Analysis
    support_levels, resistance_levels = find_support_resistance_levels(df, lookback=15, min_touches=2)
    current_price = latest['close']
    nearest_support, nearest_resistance = get_nearest_levels(
        current_price, support_levels, resistance_levels, max_distance=0.5
    )
    
    # Check if price is near support/resistance
    if nearest_support:
        distance_to_support = ((current_price - nearest_support['price']) / current_price) * 100
        if distance_to_support < 0.2:  # Very close to support
            buy_signals += 3
            signal_details.append(f"Near Strong Support: {nearest_support['price']:.3f} (Strength: {nearest_support['strength']})")
        elif distance_to_support < 0.3:
            buy_signals += 2
            signal_details.append(f"Approaching Support: {nearest_support['price']:.3f}")
    
    if nearest_resistance:
        distance_to_resistance = ((nearest_resistance['price'] - current_price) / current_price) * 100
        if distance_to_resistance < 0.2:  # Very close to resistance
            sell_signals += 3
            signal_details.append(f"Near Strong Resistance: {nearest_resistance['price']:.3f} (Strength: {nearest_resistance['strength']})")
        elif distance_to_resistance < 0.3:
            sell_signals += 2
            signal_details.append(f"Approaching Resistance: {nearest_resistance['price']:.3f}")
    
    # 7. Candlestick Pattern Analysis (High Reliability Patterns)
    candlestick_patterns = detect_patterns(df)
    for pattern in candlestick_patterns:
        if pattern['signal'] == 'BUY':
            buy_signals += pattern['strength']
            signal_details.append(f"{pattern['name']} ({pattern['reliability']})")
        elif pattern['signal'] == 'SELL':
            sell_signals += pattern['strength']
            signal_details.append(f"{pattern['name']} ({pattern['reliability']})")
    
    # 8. Next Candle Prediction (Critical for 1-min Quotex trading) - DO THIS BEFORE FINAL CALCULATION
    next_candle_prediction = predict_next_candle(df)
    
    # Integrate prediction into signal scoring (HIGH WEIGHT for accuracy)
    if next_candle_prediction['entry_signal'] == 'BUY' and next_candle_prediction['confidence'] > 70:
        buy_signals += 5  # High weight for high confidence predictions
        signal_details.append(f"Next Candle: {next_candle_prediction['predicted_type']} (Confidence: {next_candle_prediction['confidence']}%)")
    elif next_candle_prediction['entry_signal'] == 'SELL' and next_candle_prediction['confidence'] > 70:
        sell_signals += 5  # High weight for high confidence predictions
        signal_details.append(f"Next Candle: {next_candle_prediction['predicted_type']} (Confidence: {next_candle_prediction['confidence']}%)")
    elif next_candle_prediction['entry_signal'] == 'BUY' and next_candle_prediction['confidence'] > 50:
        buy_signals += 3
        signal_details.append(f"Next Candle Prediction: {next_candle_prediction['predicted_type']}")
    elif next_candle_prediction['entry_signal'] == 'SELL' and next_candle_prediction['confidence'] > 50:
        sell_signals += 3
        signal_details.append(f"Next Candle Prediction: {next_candle_prediction['predicted_type']}")
    elif next_candle_prediction['entry_signal'] == 'WEAK BUY':
        buy_signals += 2
    elif next_candle_prediction['entry_signal'] == 'WEAK SELL':
        sell_signals += 2
    
    # Generate final signal with confidence
    signal_strength = abs(buy_signals - sell_signals)
    total_signals = buy_signals + sell_signals
    
    if total_signals == 0:
        return ("⚠️ No clear signal at this moment.", 
                support_levels[:3], 
                resistance_levels[:3], 
                candlestick_patterns,
                nearest_support,
                nearest_resistance,
                next_candle_prediction)
    
    confidence = (signal_strength / total_signals) * 100 if total_signals > 0 else 0
    
    # Require minimum 5 points difference and 60% confidence for strong signal
    if buy_signals > sell_signals and signal_strength >= 5 and confidence >= 60:
        details_str = " | ".join(signal_details[:3])  # Show top 3 details
        signal_text = f"🔼 STRONG BUY Signal (Confidence: {confidence:.1f}%) | {details_str}"
    elif sell_signals > buy_signals and signal_strength >= 5 and confidence >= 60:
        details_str = " | ".join(signal_details[:3])
        signal_text = f"🔽 STRONG SELL Signal (Confidence: {confidence:.1f}%) | {details_str}"
    elif buy_signals > sell_signals:
        details_str = " | ".join(signal_details[:2]) if signal_details else ""
        signal_text = f"📈 WEAK BUY Signal (Confidence: {confidence:.1f}%) | {details_str}"
    elif sell_signals > buy_signals:
        details_str = " | ".join(signal_details[:2]) if signal_details else ""
        signal_text = f"📉 WEAK SELL Signal (Confidence: {confidence:.1f}%) | {details_str}"
    else:
        signal_text = "⚠️ Mixed signals - Wait for clearer direction."
    
    return (signal_text, 
            support_levels[:3], 
            resistance_levels[:3], 
            candlestick_patterns,
            nearest_support,
            nearest_resistance,
            next_candle_prediction)
