# bot.py

from datetime import datetime
import pytz
import pandas as pd
from apscheduler.schedulers.blocking import BlockingScheduler
from data_fetch import get_chfjpy_price, get_ohlc_data
from signal_engine import get_signal

def get_recent_candles(df, count=5):
    """Get the last N candles and return their colors (green/red) with local time"""
    if df is None or len(df) < count:
        return []
    
    candles = []
    for i in range(count, 0, -1):  # Get last 5, 4, 3, 2, 1 (oldest to newest)
        if len(df) >= i:
            candle = df.iloc[-i]
            is_bullish = candle['close'] > candle['open']
            color = "🟢 Green" if is_bullish else "🔴 Red"
            change = ((candle['close'] - candle['open']) / candle['open']) * 100
            
            # Get timestamp and convert to local time
            timestamp_str = None
            try:
                # Direct access to timestamp column
                ts_value = candle.get('timestamp') if hasattr(candle, 'get') else candle['timestamp'] if 'timestamp' in candle else None
                
                if ts_value is not None:
                    # Parse timestamp - handle string, pandas Timestamp, or datetime
                    if isinstance(ts_value, str):
                        dt = pd.to_datetime(ts_value)
                    elif isinstance(ts_value, pd.Timestamp):
                        dt = ts_value.to_pydatetime()
                    else:
                        dt = pd.to_datetime(ts_value)
                    
                    # Handle timezone conversion
                    if hasattr(dt, 'tzinfo'):
                        if dt.tzinfo is None:
                            # No timezone - assume UTC and convert to local
                            dt = pytz.utc.localize(dt).astimezone()
                        else:
                            # Has timezone - convert to local
                            dt = dt.astimezone()
                    
                    # Format as H:MM (like 1:50, not 01:50)
                    hour = dt.hour
                    minute = dt.minute
                    timestamp_str = f"{hour}:{minute:02d}"
            except Exception:
                # Fallback: calculate time based on current time minus minutes
                try:
                    from datetime import timedelta
                    current_time = datetime.now()
                    minutes_ago = count - i
                    past_time = current_time - timedelta(minutes=minutes_ago)
                    hour = past_time.hour
                    minute = past_time.minute
                    timestamp_str = f"{hour}:{minute:02d}"
                except:
                    timestamp_str = None
            
            candles.append({
                'color': color,
                'is_bullish': is_bullish,
                'open': candle['open'],
                'close': candle['close'],
                'change': change,
                'time': timestamp_str
            })
    
    return candles

def check_signal():
    """Check and print signal every minute"""
    try:
        # Get current time in local timezone
        current_time = datetime.now()
        current_time_str = current_time.strftime("%Y-%m-%d %H:%M:%S")
        # Format as H:MM (like 1:50, not 01:50)
        hour = current_time.hour
        minute = current_time.minute
        current_time_short = f"{hour}:{minute:02d}"
        print(f"\n{'='*60}")
        print(f"⏰ Time: {current_time_str} ({current_time_short})")
        print(f"{'='*60}")
        
        # Fetch data with 1-minute interval
        df = get_ohlc_data(interval='1min', outputsize=100)
        if df is None:
            print("❌ Failed to retrieve OHLC data. Retrying next minute...")
            return
        
        # Get current price
        try:
            price = get_chfjpy_price()
            print(f"📈 CHF/JPY Price: {price:.3f}")
        except Exception as e:
            print(f"⚠️ Could not fetch current price: {e}")
            price = df.iloc[-1]['close']
            print(f"📈 CHF/JPY Price (from OHLC): {price:.3f}")
        
        # Display Recent Candles (Last 5) with local time
        recent_candles = get_recent_candles(df, count=5)
        if recent_candles:
            print(f"\n🕯️  Recent Candles (Last {len(recent_candles)}):")
            candle_labels = []
            for i, candle in enumerate(recent_candles):
                candle_num = len(recent_candles) - i  # 5, 4, 3, 2, 1 (oldest to newest)
                if candle_num == 1:
                    label = "Most Recent"
                elif candle_num == 2:
                    label = "2 Candles Ago"
                elif candle_num == 3:
                    label = "3 Candles Ago"
                elif candle_num == 4:
                    label = "4 Candles Ago"
                else:
                    label = f"{candle_num} Candles Ago"
                
                color_name = candle['color'].split()[1]  # Just "Green" or "Red"
                candle_labels.append(color_name)
                
                # Display with IST time
                time_str = f"[{candle['time']}]" if candle.get('time') else ""
                print(f"   {label} {time_str}: {candle['color']} | "
                      f"Open: {candle['open']:.3f} → Close: {candle['close']:.3f} "
                      f"({candle['change']:+.3f}%)")
            
            # Summary line showing pattern
            candles_summary = " → ".join(candle_labels)
            print(f"   📊 Pattern: {candles_summary}")
        
        # Get signal with support/resistance and patterns
        result = get_signal(df)
        signal = result[0]
        support_levels = result[1] if len(result) > 1 else []
        resistance_levels = result[2] if len(result) > 2 else []
        candlestick_patterns = result[3] if len(result) > 3 else []
        nearest_support = result[4] if len(result) > 4 else None
        nearest_resistance = result[5] if len(result) > 5 else None
        next_candle_prediction = result[6] if len(result) > 6 else None
        
        print(f"\n{signal}")
        
        # Display Next Candle Prediction (CRITICAL for Quotex)
        if next_candle_prediction:
            print(f"\n🔮 NEXT CANDLE PREDICTION (1-Min Quotex):")
            direction_emoji = "🔼" if next_candle_prediction['direction'] == 'BULLISH' else "🔽" if next_candle_prediction['direction'] == 'BEARISH' else "➡️"
            signal_emoji = "✅" if next_candle_prediction['entry_signal'] in ['BUY', 'SELL'] else "⚠️"
            
            print(f"   {direction_emoji} Direction: {next_candle_prediction['direction']}")
            print(f"   📊 Predicted Type: {next_candle_prediction['predicted_type']}")
            print(f"   {signal_emoji} Entry Signal: {next_candle_prediction['entry_signal']}")
            print(f"   🎯 Confidence: {next_candle_prediction['confidence']}%")
            
            if 'predicted_price_range' in next_candle_prediction:
                price_range = next_candle_prediction['predicted_price_range']
                print(f"   📈 Expected Range: {price_range['low']:.3f} - {price_range['high']:.3f}")
            
            if next_candle_prediction.get('reasoning'):
                print(f"   💡 Key Reasons:")
                for reason in next_candle_prediction['reasoning'][:3]:
                    print(f"      • {reason}")
            
            if next_candle_prediction['entry_signal'] in ['BUY', 'SELL'] and next_candle_prediction['confidence'] > 70:
                print(f"   ⚡ HIGH CONFIDENCE SIGNAL - Ready for Quotex Entry!")
        
        # Display Support/Resistance Levels
        if support_levels or resistance_levels or nearest_support or nearest_resistance:
            print(f"\n🏛️  Support & Resistance Levels:")
            if nearest_support:
                print(f"   🟢 Nearest Support: {nearest_support['price']:.3f} (Distance: {nearest_support['distance']:.2f}% | Strength: {nearest_support['strength']})")
            if support_levels:
                print(f"   📊 Top Support Levels:")
                for i, level in enumerate(support_levels[:3], 1):
                    print(f"      {i}. {level['price']:.3f} (Strength: {level['strength']}, Touches: {level['touches']})")
            
            if nearest_resistance:
                print(f"   🔴 Nearest Resistance: {nearest_resistance['price']:.3f} (Distance: {nearest_resistance['distance']:.2f}% | Strength: {nearest_resistance['strength']})")
            if resistance_levels:
                print(f"   📊 Top Resistance Levels:")
                for i, level in enumerate(resistance_levels[:3], 1):
                    print(f"      {i}. {level['price']:.3f} (Strength: {level['strength']}, Touches: {level['touches']})")
        
        # Display Candlestick Patterns
        if candlestick_patterns:
            print(f"\n🕯️  Detected Candlestick Patterns:")
            for pattern in candlestick_patterns:
                signal_emoji = "🔼" if pattern['signal'] == 'BUY' else "🔽"
                print(f"   {signal_emoji} {pattern['name']} → {pattern['signal']} ({pattern['reliability']})")
        
        # Additional market info
        latest = df.iloc[-1]
        print(f"\n📊 Market Info:")
        print(f"   Open: {latest['open']:.3f} | High: {latest['high']:.3f}")
        print(f"   Low: {latest['low']:.3f} | Close: {latest['close']:.3f}")
        
        print(f"{'='*60}\n")
        
    except Exception as e:
        print(f"❌ Error during signal check: {e}")
        print(f"   Will retry next minute...\n")

def main():
    """Start the bot with 1-minute interval scheduling"""
    print("🚀 Starting CHF/JPY Trading Bot")
    print("📊 Signal Engine: Enhanced Multi-Indicator Analysis")
    print("⏱️  Interval: 1 minute")
    print("🔄 Running continuously...\n")
    
    # Run initial check
    check_signal()
    
    # Schedule to run every minute
    scheduler = BlockingScheduler(timezone=pytz.utc)
    scheduler.add_job(
        check_signal,
        'interval',
        minutes=1,
        id='signal_check',
        replace_existing=True
    )
    
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        print("\n\n🛑 Bot stopped by user")
        scheduler.shutdown()

if __name__ == "__main__":
    main()
