#!/bin/bash
# ============================================================
# 三刀流 v6 — Portfolio Agent 啟動腳本 (macOS)
# ============================================================
# 用法：
#   ./start_portfolio.sh              # 單次 dry-run
#   ./start_portfolio.sh --loop       # 每4小時循環 dry-run
#   ./start_portfolio.sh --loop --live # 實盤資金重新分配

set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BOT_DIR="$SCRIPT_DIR/pionex-bot"
PYTHON="$SCRIPT_DIR/.venv/bin/python"

if [ ! -f "$PYTHON" ]; then
    PYTHON="$(which python3)"
fi

# 載入 .env
if [ -f "$SCRIPT_DIR/.env" ]; then
    export $(grep -v '^#' "$SCRIPT_DIR/.env" | grep -v '^$' | xargs)
fi

echo "=================================================="
echo "  三刀流 v6 — Portfolio Agent"
echo "  Capital: ${PORTFOLIO_CAPITAL:-500} USDT"
echo "=================================================="

cd "$BOT_DIR"
exec "$PYTHON" portfolio_agent.py "$@"
