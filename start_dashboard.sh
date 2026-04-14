#!/bin/bash
# ============================================================
# 三刀流 v6 — Dashboard 啟動腳本 (macOS)
# ============================================================
# 用法：
#   ./start_dashboard.sh           # 預設 port 8080
#   ./start_dashboard.sh --port 9090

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

PORT="${DASHBOARD_PORT:-8080}"

echo "=================================================="
echo "  三刀流 v6 — Dashboard"
echo "  http://localhost:$PORT"
echo "=================================================="

cd "$BOT_DIR"
exec "$PYTHON" dashboard.py --port "$PORT" "$@"
