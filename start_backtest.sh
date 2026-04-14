#!/bin/bash
# ============================================================
# 三刀流 v6 — Backtest 啟動腳本 (macOS)
# ============================================================
# 用法：
#   ./start_backtest.sh                         # BTC 1H
#   BT_SYMBOL=ETH_USDT_PERP ./start_backtest.sh # ETH
#   BT_INTERVAL=4H ./start_backtest.sh          # 4H interval
#   BT_LB=100 BT_GY=30 BT_ZF=10 ./start_backtest.sh  # 自訂參數

set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BOT_DIR="$SCRIPT_DIR/pionex-bot"
PYTHON="$SCRIPT_DIR/.venv/bin/python"

if [ ! -f "$PYTHON" ]; then
    PYTHON="$(which python3)"
fi

echo "=================================================="
echo "  三刀流 v6 — Backtest Engine"
echo "  Symbol:   ${BT_SYMBOL:-BTC_USDT_PERP}"
echo "  Interval: ${BT_INTERVAL:-60M}"
echo "  MA:       LB=${BT_LB:-200} GY=${BT_GY:-50} ZF=${BT_ZF:-20}"
echo "=================================================="

cd "$BOT_DIR"
exec "$PYTHON" backtest_three_kingdoms.py "$@"
