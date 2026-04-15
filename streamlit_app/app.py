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

# ── 樣式（仿 HTML 版） ──────────────────────────────────
st.markdown("""
<style>
  .stApp { background: #050a0e; }
  h1, h2, h3 { font-family: monospace; color: #00d4ff; letter-spacing: 2px; }
  .long-badge { background: rgba(0,255,136,.15); border: 1px solid #00ff88; color: #00ff88; padding: 4px 12px; border-radius: 4px; font-family: monospace; font-weight: 900; }
  .short-badge { background: rgba(255,51,102,.15); border: 1px solid #ff3366; color: #ff3366; padding: 4px 12px; border-radius: 4px; font-family: monospace; font-weight: 900; }
  .hold-badge { background: rgba(74,122,155,.15); border: 1px solid #4a7a9b; color: #4a7a9b; padding: 4px 12px; border-radius: 4px; font-family: monospace; font-weight: 900; }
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

    col1, col2, col3 = st.columns([2, 2, 3])
    with col1:
        st.markdown(f"### {meta['name']}")
    with col2:
        st.metric(
            label="現價 (USDT)",
            value=f"{last_close:,.{meta['dp']}f}",
            delta=f"{chg_pct:+.2f}%",
        )
    with col3:
        direction = s.get("current_direction", 0)
        sig_name = SIG_NAMES.get(s.get("sig_state", 0), "")
        st.markdown(signal_badge_html(direction, sig_name), unsafe_allow_html=True)
        if s.get("last_check"):
            try:
                dt = datetime.fromisoformat(s["last_check"].replace("Z", "+00:00"))
                dt_tw = dt.astimezone(TZ_TAIPEI)
                st.caption(f"最後掃描：{dt_tw.strftime('%Y-%m-%d %H:%M')} 台北")
            except Exception:
                pass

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

    overview_rows = []
    for key, meta in BOTS_META.items():
        s = state.get(key, {})
        t = fetch_ticker(meta["symbol"])
        price = t["price"] if t else 0
        direction = s.get("current_direction", 0)
        sig = SIG_NAMES.get(s.get("sig_state", 0), "--")
        dir_txt = "🟢 LONG" if direction == 1 else ("🔴 SHORT" if direction == -1 else "⚪ HOLD")
        overview_rows.append({
            "標的": meta["name"],
            "現價": f"{price:,.{meta['dp']}f}" if price else "--",
            "信號": sig,
            "方向": dir_txt,
            "今日翻轉": s.get("flips_today", 0),
        })

    st.dataframe(
        pd.DataFrame(overview_rows),
        use_container_width=True,
        hide_index=True,
        column_config={
            "標的": st.column_config.TextColumn(width="small"),
            "現價": st.column_config.TextColumn(width="medium"),
            "信號": st.column_config.TextColumn(width="medium"),
            "方向": st.column_config.TextColumn(width="small"),
            "今日翻轉": st.column_config.NumberColumn(width="small"),
        },
    )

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
