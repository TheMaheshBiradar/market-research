
# Nifty 500 Supertrend Analyzer - User Manual

## 1. Overview
This is a Supertrend Backtesting and Analysis tool for Nifty 500 stocks. 
It calculates Buy/Sell signals based on Supertrend (10,3) on 5 years of historical data and visualizes performance via a web dashboard.

---

## 2. Files to Share
You need to copy the entire `equity_backtesting` folder to the target computer. 
Ensure the folder contains:

1.  **`app.py`**: The main Streamlit Dashboard application.
2.  **`stock_analysis_detailed.py`**: The core analysis script (fetches data, calculates returns).
3.  **`nifty500.csv`**: The list of 500 stock tickers.
4.  **`requirements.txt`**: List of Python libraries needed.
5.  *(Optional but recommended)*: `nifty500_analysis_detailed.csv` and `nifty500_trade_log.csv` (if you want pre-calculated data).

---

## 3. Installation Guide (Target Computer)

### Step 1: Install Python
Ensure Python 3.10 or higher is installed. 
Download from: https://www.python.org/downloads/

### Step 2: Open Terminal / Command Prompt
Navigate to the folder where you copied the files:
```bash
cd equity_backtesting
```

### Step 3: Install Dependencies
Run the following command to install required libraries:
```bash
pip install -r requirements.txt
```

---

## 4. How to Run

### Option A: Run Dashboard (Recommended)
This command launches the interactive web interface:
```bash
streamlit run app.py
```
*   It should automatically open in your browser (e.g., `http://localhost:8501`).
*   If data is missing, click the **"🔄 Run Full Analysis"** button in the sidebar. This may take 5-10 minutes for 500 stocks.

### Option B: Run Analysis Only (Background)
If you only want to generate the CSV reports without the UI:
```bash
python stock_analysis_detailed.py
```

---

## 5. Using the Dashboard
1.  **Market Overview**: 
    *   See a colored table of all 500 stocks with their current Buy/Sell status and annual returns.
    *   Click on **Any Row** to jump to details.
2.  **Stock Details**:
    *   View **Win Rate**, **Total Return**, and **Max Drawdown** for 2025.
    *   See a detailed **Trade History** table (Entry/Exit/PnL).
    *   Click **View on TradingView** or **View on Screener** to analyze charts externally.

---

## 6. Troubleshooting
*   **"No analysis data found"**: Click the "Run Full Analysis" button in the sidebar.
*   **"Command not found: streamlit"**: Ensure you ran `pip install -r requirements.txt` successfully.
*   **Internet Error**: The tool requires an active internet connection to download stock data from Yahoo Finance.
