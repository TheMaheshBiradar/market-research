
import pandas as pd
import yfinance as yf
import numpy as np
import datetime
import os

# Configuration
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_CSV = os.path.join(BASE_DIR, 'nifty500.csv')
OUTPUT_CSV = os.path.join(BASE_DIR, 'nifty500_analysis_detailed.csv')
TRADE_LOG_CSV = os.path.join(BASE_DIR, 'nifty500_trade_log.csv')
SAMPLE_SIZE = None  # Process all stocks
START_DATE = '2021-01-01'
END_DATE = '2026-01-01'

def load_tickers():
    if not os.path.exists(INPUT_CSV):
        print(f"Error: {INPUT_CSV} not found.")
        return []
    df = pd.read_csv(INPUT_CSV)
    if 'Symbol' not in df.columns:
        print("Error: 'Symbol' column not found in CSV.")
        return []
    tickers = df['Symbol'].tolist()
    return [f"{t}.NS" for t in tickers]

# --- INDICATORS (Manual Implementation) ---
def calculate_atr(df, length=10):
    high = df['High']
    low = df['Low']
    close = df['Close']
    
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    
    atr = tr.ewm(alpha=1/length, adjust=False).mean()
    return atr

def calculate_supertrend(df, period=10, multiplier=3):
    # Calculate ATR
    df['ATR'] = calculate_atr(df, length=period)
    
    # Basic Bands
    hl2 = (df['High'] + df['Low']) / 2
    df['Basic_Upper'] = hl2 + (multiplier * df['ATR'])
    df['Basic_Lower'] = hl2 - (multiplier * df['ATR'])
    
    # Final Bands Initialization
    final_upper = np.zeros(len(df))
    final_lower = np.zeros(len(df))
    supertrend = np.zeros(len(df))
    direction = np.zeros(len(df), dtype=int)
    
    close = df['Close'].values
    basic_upper = df['Basic_Upper'].values
    basic_lower = df['Basic_Lower'].values
    
    # First valid index (might be NaN at start due to ATR)
    # We'll just iterate safely
    for i in range(1, len(df)):
        # Upper
        if np.isnan(basic_upper[i]): continue
        
        if basic_upper[i] < final_upper[i-1] or close[i-1] > final_upper[i-1]:
            final_upper[i] = basic_upper[i]
        else:
            final_upper[i] = final_upper[i-1]
            
        # Lower
        if basic_lower[i] > final_lower[i-1] or close[i-1] < final_lower[i-1]:
            final_lower[i] = basic_lower[i]
        else:
            final_lower[i] = final_lower[i-1]
            
        # Trend
        if direction[i-1] == 1:
            if close[i] < final_lower[i]:
                direction[i] = -1
                supertrend[i] = final_upper[i]
            else:
                direction[i] = 1
                supertrend[i] = final_lower[i]
        else:
            if close[i] > final_upper[i]:
                direction[i] = 1
                supertrend[i] = final_lower[i]
            else:
                direction[i] = -1
                supertrend[i] = final_upper[i]
                
    df['SuperTrend_Direction'] = direction
    return df

def calculate_supertrend_returns(ticker_symbol):
    try:
        # Fetch Data
        df = yf.download(ticker_symbol, start=START_DATE, end=END_DATE, progress=False, interval="1d")
        
        if df.empty:
            return None

        # Flatten MultiIndex columns if present
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        # Calculate Supertrend
        df = calculate_supertrend(df, period=10, multiplier=3)
        
        # Calculate Daily Returns
        df['Daily_Return'] = df['Close'].pct_change()
        
        # Initialize Annual Returns Dict
        years = range(2021, 2026)
        annual_returns = {str(y): 0.0 for y in years}
        
        current_status = "BUY" if df['SuperTrend_Direction'].iloc[-1] == 1 else "SELL"

        for year in years:
            df_year = df[df.index.year == year]
            if df_year.empty:
                continue
            
            # Filter for Buy periods (Direction == 1)
            buy_mask = df_year['SuperTrend_Direction'] == 1
            buy_returns = df_year.loc[buy_mask, 'Daily_Return'].dropna()
            
            if not buy_returns.empty:
                total_ret = (1 + buy_returns).prod() - 1
                annual_returns[str(year)] = round(total_ret * 100, 2) # Percent
        
        
        # Track Signals & Trade Performance
        signals = []
        trade_pnl_list = [] # List of % returns for each completed trade
        entry_price = 0
        entry_date = None
        
        df['Prev_Direction'] = df['SuperTrend_Direction'].shift(1)
        signal_rows = df[df['SuperTrend_Direction'] != df['Prev_Direction']].dropna()
        
        # Determine initial state (if we started inside a trend, we ignore it for trade stats strictly)
        # But for 'signals' list we still log flips.
        
        for date, row in signal_rows.iterrows():
            price = row['Close']
            curr_dir = row['SuperTrend_Direction']
            
            signal_type = "BUY" if curr_dir == 1 else "SELL"
            
            # --- Trade PnL Logic ---
            # If we bought previously, and now we sell:
            if signal_type == "SELL" and entry_price > 0:
                # Trade Closed
                # Return = (Exit - Entry) / Entry
                trade_ret = (price - entry_price) / entry_price
                trade_pnl_list.append(trade_ret)
                entry_price = 0 # Reset
                
            # If we buy now:
            elif signal_type == "BUY":
                entry_price = price
                entry_date = date
            
            signals.append({
                'Ticker': ticker_symbol,
                'Date': date.strftime('%Y-%m-%d'),
                'Signal': signal_type,
                'Price': round(price, 2)
            })
            
        # Calculate failure stats
        total_trades = len(trade_pnl_list)
        # Failure: Gain < 1% (0.01)
        failed_trades = sum(1 for ret in trade_pnl_list if ret < 0.01)
        
        return {
            'Ticker': ticker_symbol,
            'Current_Status': current_status,
            'Return_2021': annual_returns['2021'],
            'Return_2022': annual_returns['2022'],
            'Return_2023': annual_returns['2023'],
            'Return_2024': annual_returns['2024'],
            'Return_2025': annual_returns['2025'],
            'Total_Trades': total_trades,
            'Failed_Trades': failed_trades, # Trades with < 1% return
            'Trade_Signals': signals
        }

    except Exception as e:
        print(f"Error processing {ticker_symbol}: {e}")
        return None

def main():
    print("Starting Stock Analysis Pipeline...")
    tickers = load_tickers()
    
    if not tickers:
        print("No tickers found.")
        return

    print(f"Loaded {len(tickers)} tickers.")
    
    # Verification Mode
    if SAMPLE_SIZE:
        print(f"Running verification on top {SAMPLE_SIZE} stocks...")
        process_tickers = tickers[:SAMPLE_SIZE]
    else:
        print("Running full analysis (Parallel)...")
        process_tickers = tickers

    results = []
    
    import concurrent.futures
    
    with concurrent.futures.ProcessPoolExecutor(max_workers=8) as executor:
        # Map returns in order, but we can also use as_completed for progress bar
        future_to_ticker = {executor.submit(calculate_supertrend_returns, t): t for t in process_tickers}
        
        count = 0
        total = len(process_tickers)
        
        for future in concurrent.futures.as_completed(future_to_ticker):
            count += 1
            ticker = future_to_ticker[future]
            try:
                data = future.result()
                if count % 10 == 0:
                    print(f"Processed {count}/{total}: {ticker}")
                if data:
                    results.append(data)
            except Exception as exc:
                print(f'{ticker} generated an exception: {exc}')
            

    # Save Main Results
    if results:
        # Separate Summary and Trades
        summary_data = []
        all_trades = []
        
        for res in results:
            # Extract trades
            if 'Trade_Signals' in res:
                all_trades.extend(res['Trade_Signals'])
                del res['Trade_Signals'] # Remove from summary DF
            
            summary_data.append(res)
            
        
        results_df = pd.DataFrame(summary_data)
        results_df.to_csv(OUTPUT_CSV, index=False)
        print(f"Analysis saved to {OUTPUT_CSV}")
        
        # --- TOP GAINERS & LOSERS SUMMARY ---
        print("\n" + "="*40)
        print("📢 PERFORMANCE SUMMARY (2025)")
        print("="*40)
        
        # Ensure Return_2025 is numeric
        results_df['Return_2025'] = pd.to_numeric(results_df['Return_2025'], errors='coerce').fillna(0)
        
        # Top 10 Gainers
        top_gainers = results_df.sort_values(by='Return_2025', ascending=False).head(10)
        print("🏆 TOP 10 GAINERS:")
        print(top_gainers[['Ticker', 'Return_2025', 'Total_Trades', 'Failed_Trades']].to_string(index=False))
        print("-" * 40)
        
        # Top 10 Losers
        top_losers = results_df.sort_values(by='Return_2025', ascending=True).head(10)
        print("📉 TOP 10 LOSERS:")
        print(top_losers[['Ticker', 'Return_2025', 'Total_Trades', 'Failed_Trades']].to_string(index=False))
        print("-" * 40)
        
        if all_trades:
            trades_df = pd.DataFrame(all_trades)
            trades_df.to_csv(TRADE_LOG_CSV, index=False)
            print(f"Detailed Trade Log saved to {TRADE_LOG_CSV}")
    else:
        print("No results generated.")

if __name__ == "__main__":
    main()
