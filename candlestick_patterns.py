# candlestick_patterns.py

import pandas as pd
import numpy as np

def get_candle_body(open_price, close_price):
    """Calculate candle body size"""
    return abs(close_price - open_price)

def get_candle_upper_shadow(high, open, close):
    """Calculate upper shadow/wick size"""
    return high - max(open, close)

def get_candle_lower_shadow(low, open, close):
    """Calculate lower shadow/wick size"""
    return min(open, close) - low

def is_bullish_candle(open_price, close_price):
    """Check if candle is bullish (green)"""
    return close_price > open_price

def is_bearish_candle(open_price, close_price):
    """Check if candle is bearish (red)"""
    return close_price < open_price

def detect_patterns(df: pd.DataFrame):
    """
    Detect high-reliability candlestick patterns (3-4 out of 5 success rate).
    Returns list of detected patterns with their signals.
    """
    if len(df) < 3:
        return []
    
    patterns = []
    
    # Get last 3-5 candles for pattern detection
    latest = df.iloc[-1]
    prev1 = df.iloc[-2] if len(df) > 1 else latest
    prev2 = df.iloc[-3] if len(df) > 2 else prev1
    prev3 = df.iloc[-4] if len(df) > 3 else prev2
    prev4 = df.iloc[-5] if len(df) > 4 else prev3
    
    # Calculate candle properties
    def candle_props(row):
        body = get_candle_body(row['open'], row['close'])
        upper_shadow = get_candle_upper_shadow(row['high'], row['open'], row['close'])
        lower_shadow = get_candle_lower_shadow(row['low'], row['open'], row['close'])
        total_range = row['high'] - row['low']
        
        return {
            'body': body,
            'upper_shadow': upper_shadow,
            'lower_shadow': lower_shadow,
            'total_range': total_range,
            'body_ratio': body / total_range if total_range > 0 else 0,
            'is_bullish': is_bullish_candle(row['open'], row['close']),
            'is_bearish': is_bearish_candle(row['open'], row['close'])
        }
    
    latest_props = candle_props(latest)
    prev1_props = candle_props(prev1)
    prev2_props = candle_props(prev2)
    prev3_props = candle_props(prev3)
    
    # 1. BULLISH ENGULFING (Very Reliable - 4/5 success rate)
    if (prev1_props['is_bearish'] and latest_props['is_bullish'] and
        latest['open'] < prev1['close'] and latest['close'] > prev1['open'] and
        latest_props['body'] > prev1_props['body'] * 1.1):
        patterns.append({
            'name': 'Bullish Engulfing',
            'signal': 'BUY',
            'reliability': 'HIGH (4/5)',
            'strength': 4
        })
    
    # 2. BEARISH ENGULFING (Very Reliable - 4/5 success rate)
    if (prev1_props['is_bullish'] and latest_props['is_bearish'] and
        latest['open'] > prev1['close'] and latest['close'] < prev1['open'] and
        latest_props['body'] > prev1_props['body'] * 1.1):
        patterns.append({
            'name': 'Bearish Engulfing',
            'signal': 'SELL',
            'reliability': 'HIGH (4/5)',
            'strength': 4
        })
    
    # 3. HAMMER (Reliable Reversal - 3.5/5 success rate)
    if (latest_props['lower_shadow'] > latest_props['body'] * 2 and
        latest_props['upper_shadow'] < latest_props['body'] * 0.3 and
        latest_props['body_ratio'] < 0.3):
        if latest_props['is_bullish']:
            patterns.append({
                'name': 'Hammer (Bullish)',
                'signal': 'BUY',
                'reliability': 'MEDIUM-HIGH (3.5/5)',
                'strength': 3
            })
        else:
            patterns.append({
                'name': 'Hammer (Bullish - Bearish Candle)',
                'signal': 'BUY',
                'reliability': 'MEDIUM-HIGH (3.5/5)',
                'strength': 3
            })
    
    # 4. SHOOTING STAR (Reliable Reversal - 3.5/5 success rate)
    if (latest_props['upper_shadow'] > latest_props['body'] * 2 and
        latest_props['lower_shadow'] < latest_props['body'] * 0.3 and
        latest_props['body_ratio'] < 0.3):
        patterns.append({
            'name': 'Shooting Star',
            'signal': 'SELL',
            'reliability': 'MEDIUM-HIGH (3.5/5)',
            'strength': 3
        })
    
    # 5. MORNING STAR (Very Reliable - 4/5 success rate)
    if len(df) >= 3:
        if (prev2_props['is_bearish'] and
            prev1_props['body_ratio'] < 0.3 and  # Small middle candle
            latest_props['is_bullish'] and
            latest['close'] > (prev2['open'] + prev2['close']) / 2 and
            latest_props['body'] > prev1_props['body'] * 2):
            patterns.append({
                'name': 'Morning Star',
                'signal': 'BUY',
                'reliability': 'HIGH (4/5)',
                'strength': 4
            })
    
    # 6. EVENING STAR (Very Reliable - 4/5 success rate)
    if len(df) >= 3:
        if (prev2_props['is_bullish'] and
            prev1_props['body_ratio'] < 0.3 and  # Small middle candle
            latest_props['is_bearish'] and
            latest['close'] < (prev2['open'] + prev2['close']) / 2 and
            latest_props['body'] > prev1_props['body'] * 2):
            patterns.append({
                'name': 'Evening Star',
                'signal': 'SELL',
                'reliability': 'HIGH (4/5)',
                'strength': 4
            })
    
    # 7. THREE WHITE SOLDIERS (Reliable - 3.5/5 success rate)
    if len(df) >= 3:
        if (prev2_props['is_bullish'] and prev1_props['is_bullish'] and latest_props['is_bullish'] and
            latest['close'] > prev1['close'] > prev2['close'] and
            latest['open'] > prev1['open'] > prev2['open']):
            patterns.append({
                'name': 'Three White Soldiers',
                'signal': 'BUY',
                'reliability': 'MEDIUM-HIGH (3.5/5)',
                'strength': 3
            })
    
    # 8. THREE BLACK CROWS (Reliable - 3.5/5 success rate)
    if len(df) >= 3:
        if (prev2_props['is_bearish'] and prev1_props['is_bearish'] and latest_props['is_bearish'] and
            latest['close'] < prev1['close'] < prev2['close'] and
            latest['open'] < prev1['open'] < prev2['open']):
            patterns.append({
                'name': 'Three Black Crows',
                'signal': 'SELL',
                'reliability': 'MEDIUM-HIGH (3.5/5)',
                'strength': 3
            })
    
    # 9. DOJI (Indecision - but powerful with confirmation - 3/5 success rate)
    if latest_props['body_ratio'] < 0.1:  # Very small body
        # Check if it's at support/resistance or after strong move
        price_change = abs((latest['close'] - prev1['close']) / prev1['close']) * 100
        if price_change > 0.15:  # Significant move before doji
            if latest['close'] > latest['open']:
                patterns.append({
                    'name': 'Doji (Bullish Reversal)',
                    'signal': 'BUY',
                    'reliability': 'MEDIUM (3/5)',
                    'strength': 2
                })
            else:
                patterns.append({
                    'name': 'Doji (Bearish Reversal)',
                    'signal': 'SELL',
                    'reliability': 'MEDIUM (3/5)',
                    'strength': 2
                })
    
    # 10. PIERCING PATTERN (Reliable - 3.5/5 success rate)
    if len(df) >= 2:
        if (prev1_props['is_bearish'] and latest_props['is_bullish'] and
            latest['open'] < prev1['close'] and
            latest['close'] > (prev1['open'] + prev1['close']) / 2 and
            latest['close'] < prev1['open']):
            patterns.append({
                'name': 'Piercing Pattern',
                'signal': 'BUY',
                'reliability': 'MEDIUM-HIGH (3.5/5)',
                'strength': 3
            })
    
    # 11. DARK CLOUD COVER (Reliable - 3.5/5 success rate)
    if len(df) >= 2:
        if (prev1_props['is_bullish'] and latest_props['is_bearish'] and
            latest['open'] > prev1['close'] and
            latest['close'] < (prev1['open'] + prev1['close']) / 2 and
            latest['close'] > prev1['open']):
            patterns.append({
                'name': 'Dark Cloud Cover',
                'signal': 'SELL',
                'reliability': 'MEDIUM-HIGH (3.5/5)',
                'strength': 3
            })
    
    return patterns

