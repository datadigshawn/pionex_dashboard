"""
🗡 三刀流 Pionex — Streamlit 雲端儀表板

資料來源：
  - Pionex 公開 API（即時 K 線，無需驗證）
  - GitHub Release `data-latest`（Mac mini 同步的最新 bot 狀態）

部署：
  Streamlit Community Cloud → repo datadigshawn/pionex_dashboard
  Main file: streamlit_app/app.py
"""
import io
import json
import os
import tempfile
import time
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ── 頁面設定 ─────────────────────────────────────────────
st.set_page_config(
    page_title="三刀流 Pionex",
    page_icon="🗡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

TZ_TAIPEI = timezone(timedelta(hours=8))

# ── 樣式（仿 HTML 版） ──────────────────────────────────
st.markdown("""
<style>
  .main { background-color: #050a0e; color: #c8e6f5; }
  .stApp { background: #050a0e; }
  h1, h2, h3 { font-family: 'Courier New', monospace; color: #00d4ff; letter-spacing: 2px; }
  .long-badge { background: rgba(0,255,136,.15); border: 1px solid #00ff88; color: #00ff88; padding: 4px 12px; border-radius: 4px; font-family: monospace; font-weight: 900; }
  .short-badge { background: rgba(255,51,102,.15); border: 1px solid #ff3366; color: #ff3366; padding: 4px 12px; border-radius: 4px; font-family: monospace; font-weight: 900; }
  .hold-badge { background: rgba(74,122,155,.15); border: 1px solid #4a7a9b; color: #4a7a9b; padding: 4px 12px; border-radius: 4px; font-family: monospace; font-weight: 900; }
  [data-testid="stMetricValue"] { font-family: monospace; }
</style>
""", unsafe_allow_html=True)


# ── 設定 ──────────────────────────────────────────────
DATA_REPO = st.secrets.get("DATA_REPO", os.environ.get("DATA_REPO", "datadigshawn/pionex_dashboard"))
DATA_TAG  = st.secrets.get("DATA_TAG",  os.environ.get("DATA_TAG",  "data-latest"))
DATA_ASSET = "pionex_state.zip"

BOTS_META = {
    "btc":  {"symbol": "BTC_USDT_PERP",  "name": "BTC ₿",      "dp": 0, "color": "#f7931a"},
    "eth":  {"symbol": "ETH_USDT_PERP",  "name": "ETH Ξ",      "dp": 2, "color": "#627eea"},
    "sol":  {"symbol": "SOL_USDT_PERP",  "name": "SOL ◎",      "dp": 2, "color": "#14f195"},
    "doge": {"symbol": "DOGE_USDT_PERP", "name": "DOGE 🐕",    "dp": 5, "color": "#c2a633"},
    "paxg": {"symbol": "PAXG_USDT_PERP", "name": "PAXG 金",    "dp": 1, "color": "#ffd700"},
    "xaut": {"symbol": "XAUT_USDT_PERP", "name": "XAUT 金",    "dp": 1, "color": "#ffb300"},
    "slvx": {"symbol": "SLVX_USDT_PERP", "name": "SLVX 銀",    "dp": 2, "color": "#c0c0c0"},
    "usox": {"symbol": "USOX_USDT_PERP", "name": "USOX 油",    "dp": 2, "color": "#2e5d8f"},
    "qqqx": {"symbol": "QQQX_USDT_PERP", "name": "QQQX 納指",  "dp": 2, "color": "#00bfff"},
}

SIG_NAMES = {1: "MAIN_LONG", 2: "MAIN_SHORT", 3: "CORR_SHORT", 4: "BOUNCE_LONG", 0: "HOLD"}


# ── 資料載入 ────────────────────────────────────────────
@st.cache_data(ttl=300, show_spinner=False)
def load_bot_state_from_github() -> dict:
    """從 GitHub Release 抓 pionex_state.zip 解壓。"""
    api = f"https://api.github.com/repos/{DATA_REPO}/releases/tags/{DATA_TAG}"
    try:
        req = urllib.request.Request(api, headers={"Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=15) as r:
            release = json.loads(r.read())
    except Exception as e:
        return {"_error": f"無法取得 release: {e}"}

    asset_url = None
    for a in release.get("assets", []):
        if a["name"] == DATA_ASSET:
            asset_url = a["browser_download_url"]
            break
    if not asset_url:
        return {"_error": f"release 內無 {DATA_ASSET}"}

    try:
        with urllib.request.urlopen(asset_url, timeout=30) as r:
            zip_data = r.read()
        state = {}
        with zipfile.ZipFile(io.BytesIO(zip_data)) as zf:
            for name in zf.namelist():
                if name.endswith(".json"):
                    bot_name = Path(name).stem
                    state[bot_name] = json.loads(zf.read(name))
                elif name.endswith(".toml"):
                    state["_bots_toml"] = zf.read(name).decode("utf-8")
        state["_synced_at"] = release.get("published_at", "")
        return state
    except Exception as e:
        return {"_error": f"解壓失敗: {e}"}


@st.cache_data(ttl=60, show_spinner=False)
def load_klines(symbol: str, interval: str = "60M", limit: int = 300) -> pd.DataFrame:
    """Pionex 公開 API。"""
    url = f"https://api.pionex.com/api/v1/market/klines?symbol={symbol}&interval={interval}&limit={limit}"
    try:
        r = httpx.get(url, timeout=15)
        r.raise_for_status()
        data = r.json()
        klines = data.get("data", {}).get("klines", []) or []
        if not klines:
            return pd.DataFrame()
        df = pd.DataFrame(klines)
        df["time"] = pd.to_datetime(df["time"].astype(np.int64), unit="ms", utc=True)
        for c in ["open", "high", "low", "close", "volume"]:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        return df.sort_values("time").reset_index(drop=True)
    except Exception as e:
        st.error(f"載入 {symbol} K 線失敗：{e}")
        return pd.DataFrame()


def sma(series: pd.Series, period: int) -> pd.Series:
    return series.rolling(period, min_periods=period).mean()


# ── UI 元件 ────────────────────────────────────────────
def render_signal_badge(direction: int, signal_name: str = "") -> str:
    if direction == 1:
        return f'<span class="long-badge">▲ LONG {signal_name}</span>'
    if direction == -1:
        return f'<span class="short-badge">▼ SHORT {signal_name}</span>'
    return f'<span class="hold-badge">— HOLD {signal_name}</span>'


def render_bot_panel(bot_key: str, state: dict):
    meta = BOTS_META[bot_key]
    s = state.get(bot_key, {})

    df = load_klines(meta["symbol"], interval="60M", limit=300)
    if df.empty:
        st.warning(f"{meta['name']} 無法取得 K 線")
        return

    # MA 計算（三刀流：劉備 200、關羽 50、張飛 20）
    df["ma_liubei"]   = sma(df["close"], 200)
    df["ma_guanyu"]   = sma(df["close"], 50)
    df["ma_zhangfei"] = sma(df["close"], 20)

    last_close = float(df["close"].iloc[-1])
    prev_close = float(df["close"].iloc[-2]) if len(df) >= 2 else last_close
    chg_pct = (last_close - prev_close) / prev_close * 100 if prev_close else 0

    # 標題行
    col1, col2, col3 = st.columns([2, 2, 3])
    with col1:
        st.markdown(f"### {meta['name']}")
    with col2:
        st.metric(
            label="現價（USDT）",
            value=f"{last_close:,.{meta['dp']}f}",
            delta=f"{chg_pct:+.2f}%",
        )
    with col3:
        direction = s.get("current_direction", 0)
        sig_name = SIG_NAMES.get(s.get("sig_state", 0), "")
        st.markdown(render_signal_badge(direction, sig_name), unsafe_allow_html=True)
        if s.get("last_check"):
            try:
                dt = datetime.fromisoformat(s["last_check"].replace("Z", "+00:00"))
                dt_tw = dt.astimezone(TZ_TAIPEI)
                st.caption(f"最後更新：{dt_tw.strftime('%Y-%m-%d %H:%M')} 台北")
            except Exception:
                pass

    # K 線圖 + MA
    fig = go.Figure()
    fig.add_trace(go.Candlestick(
        x=df["time"], open=df["open"], high=df["high"], low=df["low"], close=df["close"],
        increasing_line_color="#00ff88", decreasing_line_color="#ff3366",
        name="K 線",
    ))
    fig.add_trace(go.Scatter(x=df["time"], y=df["ma_liubei"],
                             line=dict(color="#ef4444", width=2), name="劉備 MA200"))
    fig.add_trace(go.Scatter(x=df["time"], y=df["ma_guanyu"],
                             line=dict(color="#f59e0b", width=2), name="關羽 MA50"))
    fig.add_trace(go.Scatter(x=df["time"], y=df["ma_zhangfei"],
                             line=dict(color="#22d3ee", width=1), name="張飛 MA20"))
    fig.update_layout(
        height=400,
        template="plotly_dark",
        paper_bgcolor="#0a1520",
        plot_bgcolor="#0a1520",
        xaxis=dict(rangeslider=dict(visible=False), gridcolor="#0d2233"),
        yaxis=dict(gridcolor="#0d2233"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        margin=dict(l=0, r=0, t=20, b=0),
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    # MA 數值 + 資訊
    c1, c2, c3, c4 = st.columns(4)
    if not pd.isna(df["ma_liubei"].iloc[-1]):
        c1.metric("劉備 MA200", f"{df['ma_liubei'].iloc[-1]:,.{meta['dp']}f}")
    if not pd.isna(df["ma_guanyu"].iloc[-1]):
        c2.metric("關羽 MA50",  f"{df['ma_guanyu'].iloc[-1]:,.{meta['dp']}f}")
    if not pd.isna(df["ma_zhangfei"].iloc[-1]):
        c3.metric("張飛 MA20",  f"{df['ma_zhangfei'].iloc[-1]:,.{meta['dp']}f}")
    if not pd.isna(df["ma_guanyu"].iloc[-1]):
        gy_dist = abs(last_close - df["ma_guanyu"].iloc[-1]) / df["ma_guanyu"].iloc[-1] * 100
        c4.metric("GY 距離", f"{gy_dist:.2f}%")

    st.caption(f"今日翻轉次數：{s.get('flips_today', 0)}｜狀態：{'已初始化' if s.get('initialized') else '未初始化'}")


# ── 主畫面 ─────────────────────────────────────────────
st.title("🗡 三刀流 Pionex 儀表板")
st.caption(f"即時 Pionex 公開 K 線 + 本機 Bot 狀態同步 · 更新 {datetime.now(TZ_TAIPEI).strftime('%Y-%m-%d %H:%M')}")

state = load_bot_state_from_github()

if "_error" in state:
    st.error(f"⚠️ 從 GitHub 載入 bot 狀態失敗：{state['_error']}")
    st.info("只顯示即時行情；bot 狀態需要 Mac mini 端同步到 GitHub Release")
else:
    synced = state.get("_synced_at", "?")
    st.success(f"✅ Bot 狀態已同步（GitHub Release: {DATA_TAG}｜published: {synced}）")

# Tab 顯示各 bot
tab_labels = [BOTS_META[k]["name"] for k in BOTS_META]
tabs = st.tabs(tab_labels)
for tab, key in zip(tabs, BOTS_META.keys()):
    with tab:
        render_bot_panel(key, state)

st.markdown("---")
st.caption("資料來源：Pionex 公開 API + GitHub Release｜不是投資建議")
