#!/bin/bash
# ============================================================
# 三刀流 v6 — Signal Manager 啟動腳本 (macOS)
# ============================================================
# 用法：
#   ./start_signal_manager.sh           # 單次執行 (dry-run)
#   ./start_signal_manager.sh --loop    # 持續循環 (dry-run)
#   ./start_signal_manager.sh --live    # 實盤模式 (謹慎！)
#   ./start_signal_manager.sh --loop --live  # 實盤持續循環

set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BOT_DIR="$SCRIPT_DIR/pionex-bot"
PYTHON="$SCRIPT_DIR/.venv/bin/python"

# fallback to system python
if [ ! -f "$PYTHON" ]; then
    PYTHON="$(which python3)"
fi

echo "=================================================="
echo "  三刀流 v6 — Signal Manager"
echo "  Python: $PYTHON"
echo "  BotDir: $BOT_DIR"
echo "=================================================="

# 載入 .env
if [ -f "$SCRIPT_DIR/.env" ]; then
    export $(grep -v '^#' "$SCRIPT_DIR/.env" | grep -v '^$' | xargs)
fi

cd "$BOT_DIR"
exec "$PYTHON" signal_manager.py "$@"
