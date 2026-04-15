"""最小測試：驗證 Streamlit Cloud 本身運作正常。"""
import streamlit as st
import time

st.set_page_config(page_title="Hello", page_icon="👋")
st.title("👋 Hello from Streamlit Cloud")
st.write(f"現在時間（伺服器）：{time.strftime('%Y-%m-%d %H:%M:%S')}")
st.write("如果你看得到這個頁面，表示 Streamlit Cloud 部署正常。")

st.divider()

st.subheader("Python 環境")
import sys, platform
st.code(f"""Python: {sys.version}
Platform: {platform.platform()}
""")

st.subheader("測試：從 GitHub 下載檔案")
try:
    import urllib.request, json
    url = "https://api.github.com/repos/datadigshawn/pionex_dashboard/releases/tags/data-latest"
    with urllib.request.urlopen(url, timeout=10) as r:
        data = json.loads(r.read())
    st.success(f"✅ GitHub OK — release 有 {len(data.get('assets', []))} 個 asset")
except Exception as e:
    st.error(f"❌ GitHub 失敗: {e}")

st.subheader("測試：呼叫 Pionex 公開 API")
try:
    import httpx
    r = httpx.get(
        "https://api.pionex.com/api/v1/market/klines?symbol=BTC_USDT_PERP&interval=60M&limit=5",
        timeout=10,
    )
    r.raise_for_status()
    n = len((r.json().get("data") or {}).get("klines") or [])
    st.success(f"✅ Pionex OK — 取得 {n} 根 K 線")
except Exception as e:
    st.error(f"❌ Pionex 失敗: {e}")

st.subheader("測試：動態計數（證明 Streamlit 支援動態）")
if "count" not in st.session_state:
    st.session_state.count = 0
if st.button("點我 +1"):
    st.session_state.count += 1
st.metric("點擊次數", st.session_state.count)
