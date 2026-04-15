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
import traceback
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

# ── 樣式（手機友善，文字大+對比高）─────────────────────
st.markdown("""
<style>
  /* 整體背景 */
  .stApp { background: #0a1020; }

  /* 標題 */
  h1 { color: #00d4ff !important; font-size: 32px !important; letter-spacing: 1px; margin-bottom: 4px; }
  h2, h3 { color: #00d4ff !important; font-size: 22px !important; letter-spacing: 1px; }

  /* Bot 總覽卡片 */
  .bot-card {
    background: linear-gradient(135deg, #0d1f33 0%, #0a1520 100%);
    border: 1px solid #1a3450;
    border-radius: 12px;
    padding: 14px;
    margin-bottom: 10px;
  }
  .bot-card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
  }
  .bot-name {
    font-size: 20px;
    font-weight: 900;
    color: #fff;
    letter-spacing: 1px;
  }
  .bot-price {
    font-family: monospace;
    font-size: 22px;
    font-weight: 700;
    color: #fff;
  }
  .bot-footer {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  .bot-signal { font-family: monospace; font-size: 13px; color: #88a8c8; font-weight: 700; }
  .bot-flips  { font-family: monospace; font-size: 12px; color: #4a7a9b; }

  /* 方向 Badge（大一點） */
  .dir-long, .dir-short, .dir-hold {
    display: inline-block;
    padding: 6px 14px;
    border-radius: 6px;
    font-family: monospace;
    font-size: 15px;
    font-weight: 900;
    letter-spacing: 1px;
  }
  .dir-long  { background: rgba(0,255,136,.2); border: 1px solid #00ff88; color: #00ff88; }
  .dir-short { background: rgba(255,51,102,.2); border: 1px solid #ff3366; color: #ff3366; }
  .dir-hold  { background: rgba(100,120,140,.2); border: 1px solid #788aa0; color: #aac0d6; }

  /* 詳情頁：大標題 */
  .detail-title {
    font-size: 36px;
    font-weight: 900;
    color: #fff;
    letter-spacing: 2px;
    margin-bottom: 8px;
  }
  .detail-price {
    font-family: monospace;
    font-size: 44px;
    font-weight: 900;
    color: #fff;
    line-height: 1.1;
  }
  .detail-change-up   { color: #00ff88; font-size: 18px; font-weight: 700; font-family: monospace; }
  .detail-change-down { color: #ff3366; font-size: 18px; font-weight: 700; font-family: monospace; }

  /* metric 強化 */
  [data-testid="stMetricValue"] {
    font-family: monospace !important;
    font-size: 24px !important;
    color: #fff !important;
  }
  [data-testid="stMetricLabel"] {
    font-size: 14px !important;
    color: #88a8c8 !important;
  }

  /* selectbox */
  .stSelectbox label { color: #88a8c8 !important; font-weight: 600; }

  /* 一般文字對比 */
  p, div { color: #c8e6f5; }
  .caption { color: #88a8c8 !important; }
</style>
""", unsafe_allow_html=True)


# ── 設定 ──────────────────────────────────────────────
def _secret(key: str, default: str = "") -> str:
    """從 st.secrets 或環境變數取值（兩者都沒有就用預設）。"""
    try:
        val = st.secrets.get(key)
        if val:
            return val
    except Exception:
        pass
    return os.environ.get(key, default)


DATA_REPO  = _secret("DATA_REPO",  "datadigshawn/pionex_dashboard")
DATA_TAG   = _secret("DATA_TAG",   "data-latest")
DATA_ASSET = "pionex_state.zip"

BOTS_META = {
    "btc":  {"symbol": "BTC_USDT_PERP",  "name": "BTC ₿",      "dp": 0},
    "eth":  {"symbol": "ETH_USDT_PERP",  "name": "ETH Ξ",      "dp": 2},
    "sol":  {"symbol": "SOL_USDT_PERP",  "name": "SOL ◎",      "dp": 2},
    "doge": {"symbol": "DOGE_USDT_PERP", "name": "DOGE 🐕",    "dp": 5},
    "paxg": {"symbol": "PAXG_USDT_PERP", "name": "PAXG 金",    "dp": 1},
    "xaut": {"symbol": "XAUT_USDT_PERP", "name": "XAUT 金",    "dp": 1},
    "slvx": {"symbol": "SLVX_USDT_PERP", "name": "SLVX 銀",    "dp": 2},
    "usox": {"symbol": "USOX_USDT_PERP", "name": "USOX 油",    "dp": 2},
    "qqqx": {"symbol": "QQQX_USDT_PERP", "name": "QQQX 納指",  "dp": 2},
}

SIG_NAMES = {1: "MAIN_LONG", 2: "MAIN_SHORT", 3: "CORR_SHORT", 4: "BOUNCE_LONG", 0: "HOLD"}


# ── 資料載入（不拋例外，回傳預設值）────────────────────────
@st.cache_data(ttl=300, show_spinner=False)
def load_bot_state_from_github() -> dict:
    api = f"https://api.github.com/repos/{DATA_REPO}/releases/tags/{DATA_TAG}"
    try:
        req = urllib.request.Request(api, headers={"Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            release = json.loads(r.read())
    except Exception as e:
        return {"_error": f"Release API: {e}"}

    asset_url = None
    for a in release.get("assets", []):
        if a.get("name") == DATA_ASSET:
            asset_url = a.get("browser_download_url")
            break
    if not asset_url:
        return {"_error": f"Release 找不到 {DATA_ASSET}"}

    try:
        with urllib.request.urlopen(asset_url, timeout=20) as r:
            zip_data = r.read()
        state: dict = {}
        with zipfile.ZipFile(io.BytesIO(zip_data)) as zf:
            for name in zf.namelist():
                if name.endswith(".json"):
                    bot_name = Path(name).stem
                    try:
                        state[bot_name] = json.loads(zf.read(name))
                    except Exception:
                        pass
                elif name.endswith(".toml"):
                    state["_bots_toml"] = zf.read(name).decode("utf-8", errors="ignore")
        state["_synced_at"] = release.get("published_at", "")
        return state
    except Exception as e:
        return {"_error": f"下載/解壓: {e}"}


@st.cache_data(ttl=60, show_spinner=False)
def load_klines(symbol: str, interval: str = "60M", limit: int = 300):
    url = f"https://api.pionex.com/api/v1/market/klines?symbol={symbol}&interval={interval}&limit={limit}"
    try:
        r = httpx.get(url, timeout=15)
        r.raise_for_status()
        data = r.json()
        klines = (data.get("data") or {}).get("klines") or []
        if not klines:
            return pd.DataFrame(), "無資料"
        df = pd.DataFrame(klines)
        df["time"] = pd.to_datetime(df["time"].astype("int64"), unit="ms", utc=True)
        for c in ["open", "high", "low", "close", "volume"]:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        return df.sort_values("time").reset_index(drop=True), None
    except Exception as e:
        return pd.DataFrame(), str(e)


def sma(series, period: int):
    return series.rolling(period, min_periods=period).mean()


# ── UI ─────────────────────────────────────────────────
def signal_badge_html(direction: int, signal_name: str = "") -> str:
    if direction == 1:
        return f'<span class="long-badge">▲ LONG {signal_name}</span>'
    if direction == -1:
        return f'<span class="short-badge">▼ SHORT {signal_name}</span>'
    return f'<span class="hold-badge">— HOLD {signal_name}</span>'


def render_bot_panel(bot_key: str, state: dict):
    meta = BOTS_META[bot_key]
    s = state.get(bot_key, {})

    with st.spinner(f"載入 {meta['name']} 即時行情..."):
        df, err = load_klines(meta["symbol"], "60M", 300)

    if err or df.empty:
        st.warning(f"⚠️ 無法取得 {meta['symbol']} K 線: {err or '空資料'}")
        return

    df["ma_liubei"]   = sma(df["close"], 200)
    df["ma_guanyu"]   = sma(df["close"], 50)
    df["ma_zhangfei"] = sma(df["close"], 20)

    last_close = float(df["close"].iloc[-1])
    prev_close = float(df["close"].iloc[-2]) if len(df) >= 2 else last_close
    chg_pct = (last_close - prev_close) / prev_close * 100 if prev_close else 0

    # 大標題 + 大價格
    chg_class = "detail-change-up" if chg_pct >= 0 else "detail-change-down"
    chg_arrow = "▲" if chg_pct >= 0 else "▼"

    direction = s.get("current_direction", 0)
    sig_name  = SIG_NAMES.get(s.get("sig_state", 0), "")
    dir_class = "dir-long" if direction == 1 else ("dir-short" if direction == -1 else "dir-hold")
    dir_icon  = "▲"         if direction == 1 else ("▼"         if direction == -1 else "—")
    dir_label = "LONG"       if direction == 1 else ("SHORT"     if direction == -1 else "HOLD")

    last_check_str = ""
    if s.get("last_check"):
        try:
            dt = datetime.fromisoformat(s["last_check"].replace("Z", "+00:00"))
            last_check_str = f"最後掃描：{dt.astimezone(TZ_TAIPEI).strftime('%m-%d %H:%M')} 台北"
        except Exception:
            pass

    st.markdown(f"""
    <div class="detail-title">{meta["name"]}</div>
    <div class="detail-price">{last_close:,.{meta['dp']}f} <span style="font-size:16px;color:#88a8c8">USDT</span></div>
    <div style="margin-top:6px">
      <span class="{chg_class}">{chg_arrow} {chg_pct:+.2f}%</span>
      &nbsp;&nbsp;
      <span class="{dir_class}">{dir_icon} {dir_label} {sig_name}</span>
    </div>
    <div style="color:#88a8c8;font-size:13px;margin-top:8px">{last_check_str}</div>
    """, unsafe_allow_html=True)

    # K 線 + MA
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

    # MA 數值
    c1, c2, c3, c4 = st.columns(4)
    lb_last = df["ma_liubei"].iloc[-1]
    gy_last = df["ma_guanyu"].iloc[-1]
    zf_last = df["ma_zhangfei"].iloc[-1]
    if pd.notna(lb_last):
        c1.metric("劉備 MA200", f"{lb_last:,.{meta['dp']}f}")
    if pd.notna(gy_last):
        c2.metric("關羽 MA50",  f"{gy_last:,.{meta['dp']}f}")
    if pd.notna(zf_last):
        c3.metric("張飛 MA20",  f"{zf_last:,.{meta['dp']}f}")
    if pd.notna(gy_last):
        gy_dist = abs(last_close - gy_last) / gy_last * 100
        c4.metric("GY 距離", f"{gy_dist:.2f}%")

    st.caption(f"今日翻轉次數：{s.get('flips_today', 0)}｜狀態：{'已初始化' if s.get('initialized') else '未初始化'}")


# ── 主畫面 ─────────────────────────────────────────────
try:
    st.title("🗡 三刀流 Pionex 儀表板")
    st.caption(f"即時 Pionex 公開 K 線 + 本機 Bot 狀態同步 · {datetime.now(TZ_TAIPEI).strftime('%Y-%m-%d %H:%M')} 台北")

    state = load_bot_state_from_github()

    if "_error" in state:
        st.error(f"⚠️ Bot 狀態載入失敗：{state['_error']}")
        st.info("只顯示即時行情；Bot 狀態需要 Mac mini 端同步到 GitHub Release")
    else:
        synced = state.get("_synced_at", "?")
        st.success(f"✅ Bot 狀態已同步（tag: {DATA_TAG}｜published: {synced}）")

    # ── 總覽表：9 個標的一覽（只拉當前價格，輕量）──────────
    st.subheader("📊 全標的總覽")

    @st.cache_data(ttl=60, show_spinner=False)
    def fetch_ticker(symbol: str):
        try:
            url = f"https://api.pionex.com/api/v1/market/tickers?symbol={symbol}"
            r = httpx.get(url, timeout=10)
            data = (r.json().get("data") or {}).get("tickers") or []
            if data:
                t = data[0]
                return {
                    "price": float(t.get("close", 0)),
                    "high": float(t.get("high", 0)),
                    "low": float(t.get("low", 0)),
                    "change_24h": float(t.get("high", 0)) - float(t.get("low", 0)),
                }
        except Exception:
            pass
        return None

    # 卡片式總覽（手機友善）
    for key, meta in BOTS_META.items():
        s = state.get(key, {})
        t = fetch_ticker(meta["symbol"])
        price = t["price"] if t else 0
        direction = s.get("current_direction", 0)
        sig = SIG_NAMES.get(s.get("sig_state", 0), "--")
        flips = s.get("flips_today", 0)

        dir_class = "dir-long" if direction == 1 else ("dir-short" if direction == -1 else "dir-hold")
        dir_icon  = "▲"          if direction == 1 else ("▼"          if direction == -1 else "—")
        dir_label = "LONG"        if direction == 1 else ("SHORT"      if direction == -1 else "HOLD")

        price_str = f"{price:,.{meta['dp']}f}" if price else "--"

        card_html = f"""
        <div class="bot-card">
          <div class="bot-card-header">
            <span class="bot-name">{meta["name"]}</span>
            <span class="bot-price">{price_str}</span>
          </div>
          <div class="bot-footer">
            <span class="{dir_class}">{dir_icon} {dir_label}</span>
            <span class="bot-signal">{sig}</span>
            <span class="bot-flips">翻轉 {flips}x</span>
          </div>
        </div>
        """
        st.markdown(card_html, unsafe_allow_html=True)

    st.markdown("---")
    st.subheader("🔍 個別標的詳情")

    # 下拉式選單（手機友善）
    bot_labels = {k: v["name"] for k, v in BOTS_META.items()}
    selected = st.selectbox(
        "選擇標的查看 K 線 + 三刀流均線",
        list(BOTS_META.keys()),
        format_func=lambda k: bot_labels[k],
        key="bot_selector",
    )
    render_bot_panel(selected, state)

    st.markdown("---")
    st.caption(f"資料來源：Pionex 公開 API + GitHub Release `{DATA_REPO}:{DATA_TAG}`｜不是投資建議")
    st.caption("💡 提示：每 60 秒 K 線自動刷新快取；狀態每 5 分鐘重讀 GitHub Release")

except Exception as e:
    st.error(f"App 發生未預期錯誤：{e}")
    st.code(traceback.format_exc())
