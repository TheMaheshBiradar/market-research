
import streamlit as st
import pandas as pd
import numpy as np
import os
import sys
from datetime import datetime

# Add current directory to path to import analysis script
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import the analysis function for single stock fetch
try:
    from stock_analysis_detailed import calculate_supertrend_returns, TRADE_LOG_CSV, OUTPUT_CSV
except ImportError:
    # Fallback if running from a different directory context
    st.error("Could not import stock_analysis_detailed. Make sure it is in the same folder.")
    st.stop()

st.set_page_config(page_title="Nifty 500 Supertrend", layout="wide")

# ==================== DATA LOADING ====================
@st.cache_data
def load_summary_data():
    if os.path.exists(OUTPUT_CSV):
        return pd.read_csv(OUTPUT_CSV)
    return pd.DataFrame()

@st.cache_data
def load_trade_log():
    if os.path.exists(TRADE_LOG_CSV):
        return pd.read_csv(TRADE_LOG_CSV)
    return pd.DataFrame()

def run_full_analysis():
    # This invokes the external script's logic to refresh all data
    # We use subprocess or just call the main function if accessible
    # But usually simpler to just call the script via shell to avoid namespace pollution
    with st.spinner("Running full Supertrend Analysis on Nifty 500... detailed logs in stats"):
        os.system(f"python3 {os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stock_analysis_detailed.py')}")
        st.cache_data.clear() # Clear cache to reload new CSVs

# ==================== PROCESS TRADES ====================
def process_trade_history(signals_df, year=2025):
    """
    Convert Buy/Sell signal rows into a Trade History table (Entry, Exit, PnL).
    """
    trades = []
    
    # Sort by date
    signals_df['Date'] = pd.to_datetime(signals_df['Date'])
    signals_df = signals_df.sort_values('Date')
    
    entry_data = None
    
    for _, row in signals_df.iterrows():
        # Check Year
        # We only care if the signal happened in the target year? 
        # Or if the trade Closed in the target year?
        # User said "trade history for 2025 signals only"
        
        sig_date = row['Date']
        
        if row['Signal'] == 'BUY':
            entry_data = {
                'Entry Date': sig_date,
                'Entry Price': row['Price']
            }
        
        elif row['Signal'] == 'SELL' and entry_data:
            # Found a pair
            exit_date = sig_date
            entry_price = entry_data['Entry Price']
            exit_price = row['Price']
            
            # Simple PnL
            pnl_pct = ((exit_price - entry_price) / entry_price) * 100
            pnl_abs = exit_price - entry_price
            
            holding_days = (exit_date - entry_data['Entry Date']).days
            
            # Filter: Check if any part of the trade touches 2025?
            # User said "2025 signals only". 
            # We will include if Entry OR Exit is in 2025.
            if entry_data['Entry Date'].year == year or exit_date.year == year:
                trades.append({
                    'Entry Date': entry_data['Entry Date'].strftime('%Y-%m-%d'),
                    'Price (In)': entry_price,
                    'Exit Date': exit_date.strftime('%Y-%m-%d'),
                    'Price (Out)': exit_price,
                    'Holding (Days)': holding_days,
                    'PnL': round(pnl_abs, 2),
                    'Return %': round(pnl_pct, 2)
                })
            
            entry_data = None # Reset
            
        # Handle Open Trades (Active Buy at end)
        # If we have an entry but no exit, it's an OPEN trade
    
    if entry_data:
        # Check if entry was in 2025
        if entry_data['Entry Date'].year == year:
             trades.append({
                'Entry Date': entry_data['Entry Date'].strftime('%Y-%m-%d'),
                'Price (In)': entry_data['Entry Price'],
                'Exit Date': 'OPEN',
                'Price (Out)': np.nan,
                'Holding (Days)': (datetime.now() - entry_data['Entry Date']).days,
                'PnL': np.nan,
                'Return %': np.nan
            })
            
    return pd.DataFrame(trades)


# ==================== HELPER METHODS ====================
def render_details(selected_ticker):
    # Fetch Fresh Data for this stock
    with st.spinner(f"Fetching fresh data for {selected_ticker}..."):
        fresh_data = calculate_supertrend_returns(selected_ticker)
    
    if fresh_data:
        # Override CSV data with Fresh Data
        ret_2025 = fresh_data.get('Return_2025', 0)
        total_trades = fresh_data.get('Total_Trades', 0)
        
        # signals list
        refresh_signals = fresh_data.get('Trade_Signals', [])
        refresh_signals_df = pd.DataFrame(refresh_signals)
        
        # Process Trade History for 2025
        trade_history_df = process_trade_history(refresh_signals_df, year=2025)
        
        # Calculate Metrics from DF
        completed_trades = trade_history_df[trade_history_df['Exit Date'] != 'OPEN']
        
        if not completed_trades.empty:
            wins = completed_trades[completed_trades['Return %'] > 0]
            win_rate = (len(wins) / len(completed_trades)) * 100
            avg_profit = completed_trades['Return %'].mean()
            
            # Calculate Max Drawdown
            equity_curve = [100]
            current_equity = 100
            
            sorted_trades = completed_trades.sort_values('Exit Date')
            
            for ret in sorted_trades['Return %']:
                current_equity = current_equity * (1 + ret/100)
                equity_curve.append(current_equity)
            
            equity_series = pd.Series(equity_curve)
            running_max = equity_series.cummax()
            drawdown = (equity_series - running_max) / running_max
            max_dd = drawdown.min() * 100 # Percent
            
        else:
            win_rate = 0
            avg_profit = 0
            max_dd = 0

        # --- DISPLAY HEADER & LINKS ---
        clean_ticker = selected_ticker.replace('.NS', '')
        tv_url = f"https://in.tradingview.com/chart/?symbol=NSE:{clean_ticker}"
        screener_url = f"https://www.screener.in/company/{clean_ticker}/consolidated/#quarters"
        
        c1, c2 = st.columns([3, 1])
        with c1:
            st.subheader(f"📊 {selected_ticker} - Performance (2025)")
        with c2:
            st.link_button("View on TradingView ↗️", tv_url)
            st.link_button("View on Screener.in ↗️", screener_url)


        
        col1, col2, col3, col4, col5 = st.columns(5)
        col1.metric("Total Return (2025)", f"{ret_2025}%")
        col2.metric("Total Trades", f"{total_trades} ({len(completed_trades)} Closed)")
        col3.metric("Win Rate", f"{win_rate:.1f}%")
        col4.metric("Avg Profit/Trade", f"{avg_profit:.2f}%")
        col5.metric("Max Drawdown", f"{max_dd:.2f}%")
        
        # --- DISPLAY TABLE ---
        st.subheader("📜 Trade History (2025 Signals)")
        
        if not trade_history_df.empty:
            def highlight_pnl(val):
                if pd.isna(val): return ''
                color = 'green' if val > 0 else 'red'
                return f'color: {color}'

            st.dataframe(
                trade_history_df.style.map(highlight_pnl, subset=['Return %', 'PnL']),
                width="stretch"
            )
        else:
            st.info("No trades found in 2025.")
            
    else:
        st.error("Failed to fetch fresh data.")



# ==================== UI LAYOUT ====================
st.title("📈 Nifty 500 Supertrend Analyzer")

# Initialize Session State
if 'view_mode' not in st.session_state:
    st.session_state.view_mode = 'overview'

sidebar = st.sidebar
sidebar.header("Controls")

if sidebar.button("🔄 Run Full Analysis (All Stocks)"):
    run_full_analysis()
    st.success("Analysis Complete! Reloading data...")

# Load Data
df_summary = load_summary_data()

if df_summary.empty:
    st.warning("No analysis data found. Please run the analysis first.")
else:
    tickers = sorted(df_summary['Ticker'].unique())
    
    # Initialize selected ticker if needed
    if 'selected_ticker' not in st.session_state:
        st.session_state.selected_ticker = tickers[0]

    # --- SIDEBAR SELECTOR ---
    # This allows direct jumping to details
    def on_sidebar_change():
        st.session_state.view_mode = 'details'
        st.session_state.selected_ticker = st.session_state.sidebar_selector

    # Sync sidebar with current selection if possible
    try:
        sb_index = tickers.index(st.session_state.selected_ticker)
    except:
        sb_index = 0
        
    sidebar.selectbox(
        "Jump to Stock", 
        tickers, 
        index=sb_index,
        key='sidebar_selector',
        on_change=on_sidebar_change
    )
    
    # --- MAIN CONTENT AREA ---
    
    if st.session_state.view_mode == 'overview':
        st.header("📋 Market Overview")
        st.caption("Click on any row to view full analysis details.")
        
        # Styling
        def highlight_status(val):
            if val == 'BUY':
                return 'color: green; font-weight: bold'
            elif val == 'SELL':
                return 'color: red; font-weight: bold'
            return ''

        def highlight_returns(val):
            try:
                if float(val) < 0:
                    return 'background-color: #ffcccc; color: darkred'
                if float(val) > 0:
                    return 'color: green'
            except:
                pass
            return ''
            
        return_cols = [c for c in df_summary.columns if 'Return_' in c]
        styled_summary = (df_summary.style
                          .map(highlight_status, subset=['Current_Status'])
                          .map(highlight_returns, subset=return_cols)
                          .format(precision=2))
        
        # Dataframe with selection
        selection = st.dataframe(
            styled_summary,
            width="stretch",
            on_select="rerun",
            selection_mode="single-row",
            hide_index=True
        )
        
        if selection.selection.rows:
            selected_index = selection.selection.rows[0]
            selected_ticker = df_summary.iloc[selected_index]['Ticker']
            st.session_state.selected_ticker = selected_ticker
            st.session_state.view_mode = 'details'
            st.rerun()

    elif st.session_state.view_mode == 'details':
        if st.button("← Back to Overview"):
            st.session_state.view_mode = 'overview'
            st.rerun()
            
        render_details(st.session_state.selected_ticker)


