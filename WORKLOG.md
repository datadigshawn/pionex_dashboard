# autoBot_Dawson — 工作紀錄

> 最後更新：2026-04-12
> 負責人：datadigshawn

---

## 一、專案概覽

### 策略名稱：三刀流 v6（Three Kingdoms）

以三國武將命名的移動平均線交叉策略，透過 Pionex 期貨網格機器人自動執行。

| 角色 | 均線 | 職能 |
|------|------|------|
| 劉備（Liu Bei）| SMA 200 | 趨勢方向（慢） |
| 關羽（Guan Yu）| SMA 50  | 進場確認（中） |
| 張飛（Zhang Fei）| SMA 20 | 加速確認（快） |

信號類型：
- `MAIN_LONG (1)` — 完整多頭排列
- `MAIN_SHORT (2)` — 完整空頭排列
- `CORR_SHORT (3)` — 修正空頭
- `BOUNCE_LONG (4)` — 反彈多頭
- `HOLD (0)` — 持倉不動

---

## 二、專案結構

```
autoBot_Dawson/
├── Makefile                          # 快速指令入口
├── WORKLOG.md                        # 本檔案
├── .gitignore
└── autobots-teaching/
    ├── index.html                    # 主儀表板
    ├── btc.html                      # BTC 三刀流信號頁 ← 新建
    ├── eth.html                      # ETH 三刀流信號頁 ← 新建
    ├── polymarket.html               # Polymarket 預測市場
    ├── nba.html                      # NBA 預測
    ├── .env                          # Telegram / Dashboard token
    ├── start_signal_manager.sh       # 啟動信號管理器（macOS）
    ├── start_dashboard.sh            # 啟動 Flask 儀表板
    ├── start_portfolio.sh            # 啟動投資組合代理
    ├── start_backtest.sh             # 執行回測
    └── pionex-bot/
        ├── signal_manager.py         # 主控制器（核心）
        ├── signal_v6.py              # 信號引擎（累加 SMA）
        ├── dashboard.py              # Flask 儀表板伺服器
        ├── client.py                 # Pionex REST API client ← 已修正 bug
        ├── utils.py                  # 工具函式（鎖、state I/O、簽名）
        ├── config.py                 # 環境變數讀取
        ├── portfolio_agent.py        # ATR 波動評分 + 倉位管理
        ├── notifier.py               # Telegram 通知
        ├── risk.py                   # 停損 / 停利 / 日損限制
        ├── backtest_three_kingdoms.py# 回測引擎（對齊 PineScript 狀態機）
        ├── three_kingdoms_v6.pine    # TradingView PineScript v6 原始碼
        ├── bots.toml                 # 9 個 Bot 設定檔（已 git track）
        ├── perp_bots_15m.toml        # 15M 短線 BTC/ETH/SOL 設定
        ├── state/                    # 執行時狀態 JSON（.gitignore）
        └── tests/
            └── test_signal_v6.py     # 11 個單元測試
```

---

## 三、API 金鑰設定

金鑰存放位置（signal_manager.py 讀取）：

```
~/.pionex/config.toml
```

```toml
[pionex]
api_key    = "你的金鑰"
secret_key = "你的密鑰"
```

驗證方法：
```bash
cd /Users/apple/Projects/autoBot_Dawson
make check-env
```

已驗證帳戶餘額：
- USDT free: ~283 USDT（部分凍結於掛單）
- BTC free: ~0.0298 BTC

---

## 四、Bot 設定（bots.toml 9 個機器人）

| Bot | 交易對 | 均線(lb/gy/zf) | 網格範圍 | 投入 | 網格數 |
|-----|--------|---------------|---------|------|--------|
| btc | BTC_USDT_PERP | 200/50/20 | 50k–120k | 150 USDT | 100 |
| eth | ETH_USDT_PERP | 200/50/20 | 1.5k–4.5k | 125 USDT | 50 |
| sol | SOL_USDT_PERP | 200/50/20 | 60–300 | 50 USDT | 50 |
| xaut | XAUT_USDT_PERP | 200/50/20 | 2k–4k | 50 USDT | 50 |
| bnb | BNB_USDT_PERP | 200/50/20 | 300–1k | 50 USDT | 50 |
| doge | DOGE_USDT_PERP | 200/50/20 | 0.05–0.5 | 50 USDT | 50 |
| slv | SLV_USDT_PERP | 200/50/20 | 20–60 | 50 USDT | 50 |
| link | LINK_USDT_PERP | 200/50/20 | 8–40 | 50 USDT | 50 |
| ada | ADA_USDT_PERP | 200/50/20 | 0.2–1.5 | 50 USDT | 50 |

---

## 五、常用指令

```bash
# 切換到專案根目錄
cd /Users/apple/Projects/autoBot_Dawson

# 安裝依賴
make install

# 單次 dry-run（測試信號）
make dry-run

# 持續 dry-run 循環（每 30 分鐘）
make loop

# 實盤循環（⚠️ 會真正下單）
make live-loop

# 啟動儀表板 http://localhost:8080
make dashboard

# 執行回測
make backtest

# 執行測試
make test
```

---

## 六、儀表板路由

| 路由 | 頁面 | 說明 |
|------|------|------|
| `/` | index.html | 主儀表板（所有 bot 概覽） |
| `/btc` | btc.html | BTC 三刀流信號 + K 線圖 |
| `/eth` | eth.html | ETH 三刀流信號 + K 線圖 |
| `/polymarket` | polymarket.html | Polymarket 預測市場 |
| `/nba` | nba.html | NBA 預測 |

API 端點：

| 端點 | 說明 |
|------|------|
| `/api/state` | 所有 bot 目前信號狀態 JSON |
| `/api/bots` | bots.toml 設定內容 |
| `/api/klines` | K 線資料（代理 Pionex） |
| `/api/pnl` | 損益摘要 |
| `/api/stream` | SSE 即時推送 |

---

## 七、Pionex 現貨交易 API — 測試結果（2026-04-12）

### 簽名方式（HMAC SHA256）

```
sign_str = "{METHOD}{path}?{sorted_params_with_timestamp}{body_compact_json}"
sig = HMAC-SHA256(secret_key, sign_str)
```

### 已驗證端點

| 端點 | 方法 | 狀態 | 備註 |
|------|------|------|------|
| `/api/v1/market/tickers` | GET | ✅ | 取得即時價格 |
| `/api/v1/account/balances` | GET | ✅ | 帳戶欄位為 `free`/`frozen`（非 `available`） |
| `/api/v1/trade/order` | POST | ✅ | 下限價單 |
| `/api/v1/trade/openOrders` | GET | ✅ | 查詢掛單 |
| `/api/v1/trade/allOrders` | GET | ✅ | 歷史訂單 |
| `/api/v1/trade/order` | DELETE | ✅（已修正） | 撤單，**orderId 必須為整數** |

### 重要發現：撤單 orderId 必須為整數

Pionex DELETE `/api/v1/trade/order` 要求 body 中的 `orderId` 為 **number 型別**，傳字串會回傳 `bad json payload`。

```python
# ❌ 錯誤（string）
{"symbol": "BTC_USDT", "orderId": "10996216538617053"}

# ✅ 正確（integer）
{"symbol": "BTC_USDT", "orderId": 10996216538617053}
```

**已修正位置：**
- `client.py:174` — `cancel_order()` 加入 `int(order_id)` 轉換
- `client.py:288` — `cancel_futures_order()` 加入 `int(order_id)` 轉換

---

## 八、現有掛單（截至 2026-04-12）

| orderId | 方向 | 數量 | 掛單價 | 金額 | 狀態 |
|---------|------|------|--------|------|------|
| 10996216538617810 | BUY | 0.002 BTC | $50,000 | $100 USDT | OPEN |

> 備註：目前 BTC 市價約 $71,651，此掛單為低於市價的限價單，需等 BTC 回落至 $50,000 才會成交。

---

## 九、已知問題與改進計畫

參見 `autobots-teaching/IMPROVEMENT_PLAN.md`（系統審計 6/10 分）

| 優先級 | 問題 | 狀態 |
|--------|------|------|
| 🔴 高 | 孤兒 bot 偵測（外部取消後重建） | ✅ 已實作於 signal_manager.py |
| 🔴 高 | cancel_order orderId 字串 bug | ✅ 已修正 client.py |
| 🟡 中 | 儀表板無認證 | ⚠️ 暫時停用，待加入 token 驗證 |
| 🟡 中 | 無停損機制 | ⚠️ risk.py 已有架構，尚未接入主流程 |
| 🟢 低 | 4H timeframe 確認 | 已有 mtf_confirm.py，未啟用 |

---

## 十一、NBA 比賽預測系統（2026-04-12 建立）

### 資料來源
| 來源 | 用途 |
|------|------|
| ESPN API `site.api.espn.com` | 今日賽程、球隊戰績、近期比賽結果、即時比分 |
| Polymarket Gamma API | 活躍NBA博彩市場、隱含勝率（邊際偵測） |

### 預測引擎（nba_predictor.py）

| 元件 | 說明 |
|------|------|
| `EloSystem` | Elo 評分系統（K=20, 主場加值 100 分） |
| `NBAPredictor` | XGBoost + Elo 混合模型，預測得分差→勝率 |
| `SpreadPredictor` | 第二 XGBoost 模型，專門預測讓分（Spread） |
| `find_edges()` | 對比模型概率 vs Polymarket 隱含概率，計算邊際值 |
| `calculate_kelly()` | 四分之一 Kelly 準則建議下注比例 |

### 模型特徵（18個）
`elo_diff`, `win_pct_diff`, `ppg_a/b`, `oppg_a/b`, `diff_a/b`, `streak_a/b`, `b2b_a/b`, `b2b_adv`, `both_b2b`, `home_away`

### 訓練結果（90天 / 631場）
- 主模型 Training RMSE：**8.05 分**（典型值 11-13）
- Spread 模型 MAE：**4.7 分**
- 回測（269場）：整體勝率 **79.9%**，強信號（>70%信心）勝率 **88.2%**

### CLI 指令
```bash
# 訓練模型
make nba-train

# 生成今日預測（含比賽 + 邊際 + 回測）
make nba-predict

# 僅查 Polymarket 邊際機會
make nba-edge

# 回測
make nba-backtest
```

### 每日自動更新
```bash
# 手動執行
bash autobots-teaching/nba_daily_update.sh

# 加入 crontab（每天 09:00 自動更新）
0 9 * * * /bin/bash /Users/apple/Projects/autoBot_Dawson/autobots-teaching/nba_daily_update.sh
```

### 檔案位置（已遷移至獨立資料夾）
```
/Users/apple/Projects/autoBot_Dawson/autobots_NBA/
├── nba_predictor.py          ← 主程式
├── nba.html                  ← 儀表板頁面
├── nba_data.json             ← 今日預測快取
├── nba_daily_update.sh       ← 每日更新腳本
└── state/
    ├── nba_model.json        ← Elo 評分 + 元資料
    ├── nba_model.xgb         ← XGBoost 主模型
    ├── nba_spread_model.xgb  ← Spread 模型
    └── nba_spread_model.json ← Spread 模型元資料
```

### 安裝需求
```bash
brew install libomp   # macOS XGBoost 依賴（已安裝）
```

---

## 十、運行狀態

- **信號管理器**：`make live-loop` 持續循環，每次檢查間隔 ~30 分鐘
- **儀表板**：`make dashboard` → http://localhost:8080
- **自動刷新**：btc.html / eth.html 每 60 秒自動更新
