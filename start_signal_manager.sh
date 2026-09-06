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

# .env 不再 export 進環境變數（2026-09-06，ADR-14 Phase 0 item 1）
# 原本 `export $(... .env ... | xargs)` 會把 PIONEX_API_KEY / PIONEX_API_SECRET /
# TELEGRAM_BOT_TOKEN / DASHBOARD_TOKEN 放進長跑程序的 environ，任何以同一使用者
# 身分執行的程序都能用 `ps eww <pid>` 被動讀到 —— 不需要碰 .env 檔就拿得到。
# 改由 Python 端 load_dotenv() 注入：實測 exec 時傳入的變數 ps 讀得到，
# 執行中以 setenv 注入的讀不到，因此密鑰不再廣播給整台機器。

cd "$BOT_DIR"
exec "$PYTHON" signal_manager.py "$@"
