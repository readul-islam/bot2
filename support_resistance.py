# support_resistance.py

import pandas as pd
import numpy as np

def find_support_resistance_levels(df: pd.DataFrame, lookback=20, min_touches=2):
    """
    Find strong support and resistance levels using swing highs and lows.
    Returns support and resistance levels with strength scores.
    """
    if len(df) < lookback * 2:
        return [], []
    
    highs = df['high'].values
    lows = df['low'].values
    closes = df['close'].values
    
    # Find swing highs (local maxima)
    swing_highs = []
    for i in range(lookback, len(highs) - lookback):
        is_swing_high = True
        for j in range(i - lookback, i + lookback + 1):
            if j != i and highs[j] >= highs[i]:
                is_swing_high = False
                break
        if is_swing_high:
            swing_highs.append((i, highs[i]))
    
    # Find swing lows (local minima)
    swing_lows = []
    for i in range(lookback, len(lows) - lookback):
        is_swing_low = True
        for j in range(i - lookback, i + lookback + 1):
            if j != i and lows[j] <= lows[i]:
                is_swing_low = False
                break
        if is_swing_low:
            swing_lows.append((i, lows[i]))
    
    # Cluster similar levels together (within 0.1% tolerance)
    def cluster_levels(levels, tolerance=0.001):
        if not levels:
            return []
        
        clusters = []
        sorted_levels = sorted(levels, key=lambda x: x[1])
        
        for idx, price in sorted_levels:
            found_cluster = False
            for cluster in clusters:
                avg_price = cluster['price']
                if abs(price - avg_price) / avg_price <= tolerance:
                    cluster['prices'].append(price)
                    cluster['indices'].append(idx)
                    cluster['price'] = np.mean(cluster['prices'])
                    cluster['touches'] += 1
                    found_cluster = True
                    break
            
            if not found_cluster:
                clusters.append({
                    'price': price,
                    'prices': [price],
                    'indices': [idx],
                    'touches': 1
                })
        
        # Filter by minimum touches and calculate strength
        filtered = []
        for cluster in clusters:
            if cluster['touches'] >= min_touches:
                # Strength based on touches and recency
                recent_touches = sum(1 for idx in cluster['indices'] if idx >= len(df) - 30)
                strength = cluster['touches'] * 2 + recent_touches * 3
                filtered.append({
                    'price': cluster['price'],
                    'strength': strength,
                    'touches': cluster['touches']
                })
        
        return sorted(filtered, key=lambda x: x['strength'], reverse=True)
    
    resistance_levels = cluster_levels(swing_highs)
    support_levels = cluster_levels(swing_lows)
    
    return support_levels, resistance_levels

def get_nearest_levels(price: float, support_levels: list, resistance_levels: list, max_distance=0.5):
    """
    Get the nearest support and resistance levels to current price.
    max_distance is in percentage (0.5 = 0.5%)
    """
    nearest_support = None
    nearest_resistance = None
    
    # Find nearest support (below price)
    for level in support_levels:
        if level['price'] < price:
            distance = ((price - level['price']) / price) * 100
            if distance <= max_distance:
                if nearest_support is None or level['price'] > nearest_support['price']:
                    nearest_support = {**level, 'distance': distance}
    
    # Find nearest resistance (above price)
    for level in resistance_levels:
        if level['price'] > price:
            distance = ((level['price'] - price) / price) * 100
            if distance <= max_distance:
                if nearest_resistance is None or level['price'] < nearest_resistance['price']:
                    nearest_resistance = {**level, 'distance': distance}
    
    return nearest_support, nearest_resistance

