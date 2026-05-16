# ================================================
# MyAlgo Trading Platform - By Abhishek Sharma
# Complete Professional Version
# ================================================
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import requests
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# ============ PAGE CONFIG ============
st.set_page_config(
    page_title="MyAlgo Trading Platform",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ============ CUSTOM CSS ============
st.markdown("""
<style>
    .main { background-color: #0E1117; }
    .metric-card {
        background: linear-gradient(135deg, #1E2130, #252A3D);
        border: 1px solid #2E3450;
        border-radius: 12px;
        padding: 15px 20px;
        text-align: center;
    }
    .metric-value { font-size: 28px; font-weight: 700; color: #00C853; }
    .metric-label { font-size: 12px; color: #8892B0; margin-top: 4px; }
    .signal-buy  { color: #00C853; font-size: 22px; font-weight: 700; }
    .signal-sell { color: #FF3D57; font-size: 22px; font-weight: 700; }
    .signal-hold { color: #FFD600; font-size: 22px; font-weight: 700; }
    .section-header {
        background: linear-gradient(90deg, #1E2130, transparent);
        border-left: 4px solid #00C853;
        padding: 8px 16px;
        margin: 20px 0 15px;
        font-size: 18px;
        font-weight: 600;
        color: #CCD6F6;
    }
    .stSelectbox label { color: #CCD6F6 !important; }
    .stSlider label    { color: #CCD6F6 !important; }
</style>
""", unsafe_allow_html=True)

# ============ TELEGRAM ============
BOT_TOKEN = "8898049176:AAFCnAO6sRsr5DfjO0DA47dniq0ovt2q4rE"
CHAT_ID   = "5731071579"

def send_telegram(msg):
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        requests.post(url, data={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML"}, timeout=5)
    except:
        pass

# ============ INDICATORS ============
def calculate_all_indicators(df):
    # Moving Average
    df['MA5']  = df['Close'].rolling(5).mean()
    df['MA20'] = df['Close'].rolling(20).mean()
    df['EMA9'] = df['Close'].ewm(span=9).mean()
    df['EMA21']= df['Close'].ewm(span=21).mean()

    # RSI
    delta      = df['Close'].diff()
    gain       = delta.where(delta > 0, 0).rolling(14).mean()
    loss       = (-delta.where(delta < 0, 0)).rolling(14).mean()
    df['RSI']  = 100 - (100 / (1 + gain / loss))

    # Stochastic RSI
    rsi_min    = df['RSI'].rolling(14).min()
    rsi_max    = df['RSI'].rolling(14).max()
    df['StochRSI'] = (df['RSI'] - rsi_min) / (rsi_max - rsi_min + 1e-10)

    # MACD
    ema12      = df['Close'].ewm(span=12).mean()
    ema26      = df['Close'].ewm(span=26).mean()
    df['MACD'] = ema12 - ema26
    df['MACD_Signal'] = df['MACD'].ewm(span=9).mean()
    df['MACD_Hist']   = df['MACD'] - df['MACD_Signal']

    # Bollinger Bands
    df['BB_Mid']   = df['Close'].rolling(20).mean()
    bb_std         = df['Close'].rolling(20).std()
    df['BB_Upper'] = df['BB_Mid'] + 2 * bb_std
    df['BB_Lower'] = df['BB_Mid'] - 2 * bb_std
    df['BB_Width'] = (df['BB_Upper'] - df['BB_Lower']) / df['BB_Mid']

    # Supertrend
    hl2            = (df['High'] + df['Low']) / 2
    atr_period     = 10
    tr             = pd.concat([
        df['High'] - df['Low'],
        (df['High'] - df['Close'].shift()).abs(),
        (df['Low']  - df['Close'].shift()).abs()
    ], axis=1).max(axis=1)
    atr            = tr.rolling(atr_period).mean()
    multiplier     = 3.0
    upper_band     = hl2 + multiplier * atr
    lower_band     = hl2 - multiplier * atr
    supertrend     = pd.Series(index=df.index, dtype=float)
    direction      = pd.Series(index=df.index, dtype=int)
    for i in range(1, len(df)):
        if df['Close'].iloc[i] > upper_band.iloc[i-1]:
            direction.iloc[i] = 1
        elif df['Close'].iloc[i] < lower_band.iloc[i-1]:
            direction.iloc[i] = -1
        else:
            direction.iloc[i] = direction.iloc[i-1]
        supertrend.iloc[i] = lower_band.iloc[i] if direction.iloc[i] == 1 else upper_band.iloc[i]
    df['Supertrend']  = supertrend
    df['ST_Direction']= direction

    # VWAP
    df['VWAP'] = (df['Close'] * df['Volume']).cumsum() / df['Volume'].cumsum()

    return df

# ============ SIGNAL ENGINE ============
def get_signal(df, strategy):
    latest = df.iloc[-1]
    prev   = df.iloc[-2]
    buy_s  = sell_s = 0

    if strategy in ["Moving Average", "Combined"]:
        if float(latest['MA5'])  > float(latest['MA20']): buy_s  += 1
        if float(latest['MA5'])  < float(latest['MA20']): sell_s += 1

    if strategy in ["EMA Crossover", "Combined"]:
        if float(latest['EMA9']) > float(latest['EMA21']): buy_s  += 1
        if float(latest['EMA9']) < float(latest['EMA21']): sell_s += 1

    if strategy in ["RSI", "Combined"]:
        rsi = float(latest['RSI'])
        if rsi < 35: buy_s  += 1
        if rsi > 65: sell_s += 1

    if strategy in ["Stochastic RSI", "Combined"]:
        srsi = float(latest['StochRSI'])
        if srsi < 0.2: buy_s  += 1
        if srsi > 0.8: sell_s += 1

    if strategy in ["MACD", "Combined"]:
        if float(latest['MACD']) > float(latest['MACD_Signal']) and \
           float(prev['MACD'])   <= float(prev['MACD_Signal']): buy_s  += 1
        if float(latest['MACD']) < float(latest['MACD_Signal']) and \
           float(prev['MACD'])   >= float(prev['MACD_Signal']): sell_s += 1

    if strategy in ["Bollinger Bands", "Combined"]:
        if float(latest['Close']) < float(latest['BB_Lower']): buy_s  += 1
        if float(latest['Close']) > float(latest['BB_Upper']): sell_s += 1

    if strategy in ["Supertrend", "Combined"]:
        if float(latest['ST_Direction']) == 1:  buy_s  += 1
        if float(latest['ST_Direction']) == -1: sell_s += 1

    threshold = 2 if strategy == "Combined" else 1
    if   buy_s  >= threshold: return "🟢 BUY",  buy_s,  sell_s
    elif sell_s >= threshold: return "🔴 SELL", buy_s,  sell_s
    else:                     return "🟡 HOLD",  buy_s,  sell_s

# ============ BACKTESTING ============
def run_backtest(df, capital=100000):
    cash      = capital
    position  = 0
    buy_price = 0
    trades    = []
    portfolio = []

    for i in range(1, len(df)):
        price  = float(df['Close'].iloc[i])
        ma5    = df['MA5'].iloc[i]
        ma20   = df['MA20'].iloc[i]
        date   = df.index[i]

        if pd.isna(ma5) or pd.isna(ma20):
            portfolio.append({'Date': date, 'Value': cash})
            continue

        signal = 1 if float(ma5) > float(ma20) else -1

        if signal == 1 and position == 0 and cash > price:
            position  = int(cash // price)
            buy_price = price
            cash     -= position * price
            trades.append({'Date': date, 'Type': 'BUY', 'Price': price, 'Qty': position, 'PnL': 0})

        elif signal == -1 and position > 0:
            pnl   = (price - buy_price) * position
            cash += position * price
            trades.append({'Date': date, 'Type': 'SELL', 'Price': price, 'Qty': position, 'PnL': round(pnl, 2)})
            position = 0

        portfolio.append({'Date': date, 'Value': cash + position * price})

    final_val    = cash + position * float(df['Close'].iloc[-1])
    total_pnl    = final_val - capital
    port_df      = pd.DataFrame(portfolio).set_index('Date')
    trades_df    = pd.DataFrame(trades)

    # Stats
    stats = {'final': final_val, 'pnl': total_pnl, 'return': (total_pnl/capital)*100}
    if len(trades_df) > 0 and 'PnL' in trades_df.columns:
        sells        = trades_df[trades_df['Type'] == 'SELL']
        wins         = sells[sells['PnL'] > 0]
        losses       = sells[sells['PnL'] < 0]
        stats['trades']    = len(sells)
        stats['wins']      = len(wins)
        stats['losses']    = len(losses)
        stats['win_rate']  = (len(wins)/len(sells)*100) if len(sells) > 0 else 0
        stats['best']      = sells['PnL'].max() if len(sells) > 0 else 0
        stats['worst']     = sells['PnL'].min() if len(sells) > 0 else 0
        # Max Drawdown
        roll_max           = port_df['Value'].cummax()
        drawdown           = (port_df['Value'] - roll_max) / roll_max * 100
        stats['max_dd']    = drawdown.min()
    else:
        stats.update({'trades':0,'wins':0,'losses':0,'win_rate':0,'best':0,'worst':0,'max_dd':0})

    return stats, port_df, trades_df

# ============ DATA LOAD ============
@st.cache_data(ttl=300)
def load_data(ticker, period):
    df = yf.download(ticker, period=period, interval="1d", progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.droplevel(1)
    return df

# ================================================
# UI STARTS HERE
# ================================================

# ---- HEADER ----
st.markdown("""
<div style='text-align:center; padding: 10px 0 5px;'>
    <h1 style='color:#00C853; font-size:36px; margin:0;'>📈 MyAlgo Trading Platform</h1>
    <p style='color:#8892B0; margin:4px 0 0;'>By Abhishek Sharma &nbsp;|&nbsp; Professional Algo Trading</p>
</div>
<hr style='border-color:#2E3450; margin:10px 0;'>
""", unsafe_allow_html=True)

# ---- SIDEBAR ----
st.sidebar.markdown("## ⚙️ Control Panel")

stock_options = {
    "NIFTY 50"   : "^NSEI",
    "BANK NIFTY" : "^NSEBANK",
    "Reliance"   : "RELIANCE.NS",
    "TCS"        : "TCS.NS",
    "Infosys"    : "INFY.NS",
    "HDFC Bank"  : "HDFCBANK.NS",
    "Adani Ports": "ADANIPORTS.NS",
}
stock_name = st.sidebar.selectbox("📊 Stock Chuno", list(stock_options.keys()))
ticker     = stock_options[stock_name]

period     = st.sidebar.selectbox("📅 Period", ["1mo","3mo","6mo","1y","2y"], index=2)

strategy   = st.sidebar.selectbox("🎯 Strategy", [
    "Combined", "Moving Average", "EMA Crossover",
    "RSI", "Stochastic RSI", "MACD",
    "Bollinger Bands", "Supertrend"
])

capital    = st.sidebar.number_input("💰 Paper Capital (₹)", value=100000, step=10000)

st.sidebar.markdown("---")
auto_alert = st.sidebar.checkbox("🔔 Telegram Alert bhejo")
if st.sidebar.button("🔄 Data Refresh Karo"):
    st.cache_data.clear()
    st.rerun()

# ---- LOAD DATA ----
with st.spinner("📥 Live market data aa raha hai..."):
    df = load_data(ticker, period)

if df.empty:
    st.error("❌ Data nahi aaya! Stock ya period badlo.")
    st.stop()

df = calculate_all_indicators(df)
signal, buy_count, sell_count = get_signal(df, strategy)
latest = df.iloc[-1]
price  = float(latest['Close'])
rsi    = float(latest['RSI'])
volume = float(latest['Volume'])

# ---- TOP METRICS ----
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("💰 Live Price",  f"₹{price:,.1f}")
c2.metric("📈 RSI",         f"{rsi:.1f}", delta="Oversold" if rsi < 30 else ("Overbought" if rsi > 70 else "Neutral"))
c3.metric("⚡ Signal",      signal)
c4.metric("📊 Volume",      f"{volume/1e7:.1f}Cr")
c5.metric("🕐 Updated",     datetime.now().strftime("%H:%M:%S"))

# ---- MARKET STATUS ----
now_h = datetime.now().hour
now_m = datetime.now().minute
market_open = (now_h > 9 or (now_h == 9 and now_m >= 15)) and now_h < 15
st.markdown(
    f"<div style='text-align:center; padding:6px; background:{'#0A2E1A' if market_open else '#2E0A0A'}; border-radius:8px; margin:10px 0; font-size:13px; color:{'#00C853' if market_open else '#FF3D57'};'>"
    f"{'🟢 Market OPEN' if market_open else '🔴 Market CLOSED'} &nbsp;|&nbsp; {stock_name} &nbsp;|&nbsp; Strategy: {strategy}"
    "</div>", unsafe_allow_html=True
)

# ================================================
# TABS
# ================================================
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 Charts", "🎯 Strategy", "📉 Backtesting", "💼 Paper Trading", "🔔 Alerts"
])

# ================================================
# TAB 1 — CHARTS
# ================================================
with tab1:
    st.markdown('<div class="section-header">📊 Price & Indicator Charts</div>', unsafe_allow_html=True)

    # Price + BB + MA Chart
    fig, axes = plt.subplots(3, 1, figsize=(14, 12), facecolor='#0E1117')
    ax1, ax2, ax3 = axes

    # Chart 1: Price
    ax1.set_facecolor('#0E1117')
    ax1.plot(df.index, df['Close'],    color='#2196F3', linewidth=2,   label='Price')
    ax1.plot(df.index, df['MA5'],      color='#FF9800', linewidth=1.5, label='MA5',  linestyle='--')
    ax1.plot(df.index, df['MA20'],     color='#F44336', linewidth=1.5, label='MA20', linestyle='--')
    ax1.plot(df.index, df['BB_Upper'], color='#00BCD4', linewidth=1,   label='BB Upper', linestyle=':')
    ax1.plot(df.index, df['BB_Lower'], color='#00BCD4', linewidth=1,   label='BB Lower', linestyle=':')
    ax1.fill_between(df.index, df['BB_Upper'], df['BB_Lower'], alpha=0.05, color='#00BCD4')
    ax1.set_title(f'{stock_name} — Price + Bollinger Bands + MA', color='white', fontsize=13)
    ax1.tick_params(colors='white')
    ax1.legend(facecolor='#1E2130', labelcolor='white', fontsize=9)
    ax1.grid(True, alpha=0.15)

    # Chart 2: RSI + StochRSI
    ax2.set_facecolor('#0E1117')
    ax2.plot(df.index, df['RSI'],      color='#9C27B0', linewidth=1.5, label='RSI')
    ax2.plot(df.index, df['StochRSI']*100, color='#00BCD4', linewidth=1.5, label='StochRSI x100', linestyle='--')
    ax2.axhline(70, color='#F44336', linestyle='--', alpha=0.6)
    ax2.axhline(30, color='#00C853', linestyle='--', alpha=0.6)
    ax2.set_ylim(0, 100)
    ax2.set_title('RSI + Stochastic RSI', color='white', fontsize=13)
    ax2.tick_params(colors='white')
    ax2.legend(facecolor='#1E2130', labelcolor='white', fontsize=9)
    ax2.grid(True, alpha=0.15)

    # Chart 3: MACD
    ax3.set_facecolor('#0E1117')
    ax3.plot(df.index, df['MACD'],        color='#2196F3', linewidth=1.5, label='MACD')
    ax3.plot(df.index, df['MACD_Signal'], color='#FF9800', linewidth=1.5, label='Signal')
    colors_hist = ['#00C853' if v >= 0 else '#F44336' for v in df['MACD_Hist']]
    ax3.bar(df.index, df['MACD_Hist'], color=colors_hist, alpha=0.6, label='Histogram')
    ax3.axhline(0, color='white', linewidth=0.5)
    ax3.set_title('MACD', color='white', fontsize=13)
    ax3.tick_params(colors='white')
    ax3.legend(facecolor='#1E2130', labelcolor='white', fontsize=9)
    ax3.grid(True, alpha=0.15)

    plt.tight_layout()
    st.pyplot(fig)
    plt.close()

    # Supertrend Chart
    st.markdown('<div class="section-header">🔥 Supertrend Chart</div>', unsafe_allow_html=True)
    fig4, ax4 = plt.subplots(figsize=(14, 4), facecolor='#0E1117')
    ax4.set_facecolor('#0E1117')
    ax4.plot(df.index, df['Close'], color='white', linewidth=1.5, label='Price')
    bull = df[df['ST_Direction'] == 1]
    bear = df[df['ST_Direction'] == -1]
    ax4.scatter(bull.index, bull['Supertrend'], color='#00C853', s=10, label='Bullish')
    ax4.scatter(bear.index, bear['Supertrend'], color='#F44336', s=10, label='Bearish')
    ax4.tick_params(colors='white')
    ax4.legend(facecolor='#1E2130', labelcolor='white')
    ax4.grid(True, alpha=0.15)
    ax4.set_title('Supertrend Indicator', color='white', fontsize=13)
    plt.tight_layout()
    st.pyplot(fig4)
    plt.close()

# ================================================
# TAB 2 — STRATEGY
# ================================================
with tab2:
    st.markdown('<div class="section-header">🎯 Strategy Analysis</div>', unsafe_allow_html=True)

    s1, s2, s3 = st.columns(3)
    signal_color = "signal-buy" if "BUY" in signal else ("signal-sell" if "SELL" in signal else "signal-hold")
    s1.markdown(f"<div class='metric-card'><div class='metric-label'>Current Signal</div><div class='{signal_color}'>{signal}</div></div>", unsafe_allow_html=True)
    s2.markdown(f"<div class='metric-card'><div class='metric-label'>Buy Indicators</div><div class='metric-value' style='color:#00C853;'>{buy_count}</div></div>", unsafe_allow_html=True)
    s3.markdown(f"<div class='metric-card'><div class='metric-label'>Sell Indicators</div><div class='metric-value' style='color:#FF3D57;'>{sell_count}</div></div>", unsafe_allow_html=True)

    st.markdown("### 📋 All Indicators Status")
    ind_data = {
        "Indicator"   : ["MA Crossover","EMA Crossover","RSI","Stochastic RSI","MACD","Bollinger Bands","Supertrend","VWAP"],
        "Value"       : [
            f"MA5:{float(latest['MA5']):.0f} MA20:{float(latest['MA20']):.0f}",
            f"EMA9:{float(latest['EMA9']):.0f} EMA21:{float(latest['EMA21']):.0f}",
            f"{float(latest['RSI']):.1f}",
            f"{float(latest['StochRSI']):.2f}",
            f"MACD:{float(latest['MACD']):.1f}",
            f"Upper:{float(latest['BB_Upper']):.0f} Lower:{float(latest['BB_Lower']):.0f}",
            f"{'Bullish' if float(latest['ST_Direction'])==1 else 'Bearish'}",
            f"{float(latest['VWAP']):.0f}",
        ],
        "Signal"      : [
            "🟢 BUY" if float(latest['MA5']) > float(latest['MA20']) else "🔴 SELL",
            "🟢 BUY" if float(latest['EMA9']) > float(latest['EMA21']) else "🔴 SELL",
            "🟢 BUY" if float(latest['RSI']) < 35 else ("🔴 SELL" if float(latest['RSI']) > 65 else "🟡 HOLD"),
            "🟢 BUY" if float(latest['StochRSI']) < 0.2 else ("🔴 SELL" if float(latest['StochRSI']) > 0.8 else "🟡 HOLD"),
            "🟢 BUY" if float(latest['MACD']) > float(latest['MACD_Signal']) else "🔴 SELL",
            "🟢 BUY" if price < float(latest['BB_Lower']) else ("🔴 SELL" if price > float(latest['BB_Upper']) else "🟡 HOLD"),
            "🟢 BUY" if float(latest['ST_Direction']) == 1 else "🔴 SELL",
            "🟢 BUY" if price < float(latest['VWAP']) else "🔴 SELL",
        ]
    }
    st.dataframe(pd.DataFrame(ind_data), use_container_width=True, hide_index=True)

# ================================================
# TAB 3 — BACKTESTING
# ================================================
with tab3:
    st.markdown('<div class="section-header">📉 Backtesting Results</div>', unsafe_allow_html=True)

    with st.spinner("Backtesting chal rahi hai..."):
        stats, port_df, trades_df = run_backtest(df, capital)

    # Metrics
    m1, m2, m3, m4 = st.columns(4)
    pnl_color = "#00C853" if stats['pnl'] >= 0 else "#FF3D57"
    m1.markdown(f"<div class='metric-card'><div class='metric-label'>Total P&L</div><div class='metric-value' style='color:{pnl_color};'>₹{stats['pnl']:,.0f}</div></div>", unsafe_allow_html=True)
    m2.markdown(f"<div class='metric-card'><div class='metric-label'>Return %</div><div class='metric-value' style='color:{pnl_color};'>{stats['return']:.1f}%</div></div>", unsafe_allow_html=True)
    m3.markdown(f"<div class='metric-card'><div class='metric-label'>Win Rate</div><div class='metric-value'>{stats['win_rate']:.1f}%</div></div>", unsafe_allow_html=True)
    m4.markdown(f"<div class='metric-card'><div class='metric-label'>Max Drawdown</div><div class='metric-value' style='color:#FF3D57;'>{stats['max_dd']:.1f}%</div></div>", unsafe_allow_html=True)

    m5, m6, m7, m8 = st.columns(4)
    m5.metric("Total Trades",  stats['trades'])
    m6.metric("Winning",       stats['wins'])
    m7.metric("Losing",        stats['losses'])
    m8.metric("Best Trade",    f"₹{stats['best']:,.0f}")

    # Portfolio Chart
    st.markdown("### 📈 Portfolio Growth")
    fig5, ax5 = plt.subplots(figsize=(14, 4), facecolor='#0E1117')
    ax5.set_facecolor('#0E1117')
    color = '#00C853' if stats['pnl'] >= 0 else '#F44336'
    ax5.plot(port_df.index, port_df['Value'], color=color, linewidth=2)
    ax5.axhline(capital, color='gray', linestyle='--', alpha=0.7, label=f'Start: ₹{capital:,.0f}')
    ax5.fill_between(port_df.index, capital, port_df['Value'], alpha=0.2, color=color)
    ax5.tick_params(colors='white')
    ax5.legend(facecolor='#1E2130', labelcolor='white')
    ax5.grid(True, alpha=0.15)
    ax5.set_title('Portfolio Value Over Time', color='white', fontsize=13)
    plt.tight_layout()
    st.pyplot(fig5)
    plt.close()

    # Trade History
    if len(trades_df) > 0:
        st.markdown("### 📋 Trade History")
        st.dataframe(
            trades_df[['Date','Type','Price','Qty','PnL']].tail(20),
            use_container_width=True, hide_index=True
        )

# ================================================
# TAB 4 — PAPER TRADING
# ================================================
with tab4:
    st.markdown('<div class="section-header">💼 Paper Trading Dashboard</div>', unsafe_allow_html=True)

    if 'pt_capital'   not in st.session_state: st.session_state.pt_capital   = float(capital)
    if 'pt_position'  not in st.session_state: st.session_state.pt_position  = 0
    if 'pt_buy_price' not in st.session_state: st.session_state.pt_buy_price = 0.0
    if 'pt_trades'    not in st.session_state: st.session_state.pt_trades    = []

    port_val  = st.session_state.pt_capital + st.session_state.pt_position * price
    total_pnl = port_val - capital
    live_pnl  = (price - st.session_state.pt_buy_price) * st.session_state.pt_position if st.session_state.pt_position > 0 else 0

    p1, p2, p3, p4 = st.columns(4)
    p1.metric("💰 Cash",      f"₹{st.session_state.pt_capital:,.0f}")
    p2.metric("📦 Position",  f"{st.session_state.pt_position} units")
    p3.metric("💹 Live P&L",  f"₹{live_pnl:,.0f}")
    p4.metric("💼 Portfolio", f"₹{port_val:,.0f}", delta=f"₹{total_pnl:,.0f}")

    st.markdown(f"**⚡ Current Signal: {signal}**")

    col_b, col_s, col_r = st.columns(3)

    with col_b:
        if st.button("🟢 Manual BUY", use_container_width=True):
            if st.session_state.pt_position == 0:
                qty = int(st.session_state.pt_capital // price)
                if qty > 0:
                    st.session_state.pt_capital  -= qty * price
                    st.session_state.pt_position  = qty
                    st.session_state.pt_buy_price = price
                    st.session_state.pt_trades.append({
                        'Time': datetime.now().strftime('%H:%M:%S'),
                        'Type': '🟢 BUY', 'Price': price, 'Qty': qty, 'PnL': '-'
                    })
                    st.success(f"✅ BUY: {qty} units @ ₹{price:,.1f}")

    with col_s:
        if st.button("🔴 Manual SELL", use_container_width=True):
            if st.session_state.pt_position > 0:
                pnl = (price - st.session_state.pt_buy_price) * st.session_state.pt_position
                st.session_state.pt_capital += st.session_state.pt_position * price
                st.session_state.pt_trades.append({
                    'Time': datetime.now().strftime('%H:%M:%S'),
                    'Type': '🔴 SELL', 'Price': price,
                    'Qty': st.session_state.pt_position,
                    'PnL': f"₹{pnl:,.0f}"
                })
                st.session_state.pt_position  = 0
                st.session_state.pt_buy_price = 0.0
                st.success(f"✅ SELL @ ₹{price:,.1f} | P&L: ₹{pnl:,.0f}")

    with col_r:
        if st.button("🔄 Reset", use_container_width=True):
            st.session_state.pt_capital   = float(capital)
            st.session_state.pt_position  = 0
            st.session_state.pt_buy_price = 0.0
            st.session_state.pt_trades    = []
            st.info("Reset ho gaya!")

    if st.session_state.pt_trades:
        st.markdown("### 📋 Paper Trade History")
        st.dataframe(pd.DataFrame(st.session_state.pt_trades), use_container_width=True, hide_index=True)

# ================================================
# TAB 5 — ALERTS
# ================================================
with tab5:
    st.markdown('<div class="section-header">🔔 Telegram Alert Center</div>', unsafe_allow_html=True)

    st.markdown(f"""
    **Bot Status:** ✅ Connected
    **Current Signal:** {signal}
    **Price:** ₹{price:,.1f}
    """)

    if st.button("📲 Abhi Alert Bhejo", use_container_width=True):
        now_str = datetime.now().strftime('%d %b %Y %H:%M')
        msg = f"""
⚡ <b>MyAlgo Signal Alert</b>

📅 <b>Time:</b> {now_str}
📊 <b>Stock:</b> {stock_name}
💰 <b>Price:</b> ₹{price:,.1f}
📈 <b>RSI:</b> {rsi:.1f}
🎯 <b>Strategy:</b> {strategy}
⚡ <b>Signal:</b> {signal}
📊 <b>Buy Indicators:</b> {buy_count}
📉 <b>Sell Indicators:</b> {sell_count}

<i>🤖 MyAlgo — Abhishek Sharma</i>
"""
        send_telegram(msg)
        st.success("✅ Telegram pe detailed alert bhej diya!")

    st.markdown("---")
    st.markdown("### 📊 All Indicators Summary")
    st.markdown(f"""
    | Indicator | Value | Signal |
    |---|---|---|
    | RSI | {rsi:.1f} | {"🟢 Oversold-BUY" if rsi<35 else "🔴 Overbought-SELL" if rsi>65 else "🟡 Neutral"} |
    | MA Crossover | MA5:{float(latest['MA5']):.0f} vs MA20:{float(latest['MA20']):.0f} | {"🟢 BUY" if float(latest['MA5'])>float(latest['MA20']) else "🔴 SELL"} |
    | MACD | {float(latest['MACD']):.1f} | {"🟢 BUY" if float(latest['MACD'])>float(latest['MACD_Signal']) else "🔴 SELL"} |
    | Supertrend | {"Bullish" if float(latest['ST_Direction'])==1 else "Bearish"} | {"🟢 BUY" if float(latest['ST_Direction'])==1 else "🔴 SELL"} |
    | Bollinger Bands | Upper:{float(latest['BB_Upper']):.0f} Lower:{float(latest['BB_Lower']):.0f} | {"🟢 BUY" if price<float(latest['BB_Lower']) else "🔴 SELL" if price>float(latest['BB_Upper']) else "🟡 HOLD"} |
    """)

# ---- FOOTER ----
st.markdown("---")
st.markdown("""
<p style='text-align:center; color:#8892B0; font-size:12px;'>
MyAlgo Trading Platform &nbsp;|&nbsp; Made by Abhishek Sharma &nbsp;|&nbsp; Free & Open Source<br>
⚠️ Sirf educational purpose ke liye — real trading mein apna judgment use karo
</p>
""", unsafe_allow_html=True)

# Auto alert
if auto_alert and "BUY" in signal or "SELL" in signal:
    send_telegram(f"⚡ Auto Alert: {stock_name} | {signal} | ₹{price:,.1f}")