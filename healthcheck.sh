#!/bin/bash
# ============================================================
# Pionex 三刀流 v6 — 每日 5:50 AM 健康檢查
# ============================================================
# 檢查 dashboard 與 signal_manager 是否在 launchd 中啟動，若停止則踢它重啟。

LOG=/Users/shawnclaw/autobot/autobot_pionex/pionex-bot/healthcheck.log
TG_TOKEN="8416888232:AAEO-GhISxE38eVwHLaVfnIaKA06DNRxp80"
TG_CHAT="-1003899552854"

log() {
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" >> "$LOG"
}

check_service() {
  local label="$1"
  local info
  info=$(launchctl list "$label" 2>/dev/null)
  if [ -z "$info" ]; then
    log "$label 沒有載入 → 重新 bootstrap"
    launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/$label.plist" 2>&1 | tee -a "$LOG"
  elif echo "$info" | grep -q '"PID" = -'; then
    log "$label 沒在執行 → 用 kickstart 踢它"
    launchctl kickstart -k "gui/$(id -u)/$label" 2>&1 | tee -a "$LOG"
  else
    local pid
    pid=$(echo "$info" | grep -oE '"PID" = [0-9]+' | grep -oE '[0-9]+')
    log "$label 正常運行（PID $pid）"
  fi
}

log "===== 每日健康檢查開始 ====="
check_service "com.pionex.dashboard"
check_service "com.pionex.signal_manager"

# 發一則每日狀態到 Telegram
summary=$(tail -30 "$LOG" | grep -E "正常運行|kickstart|bootstrap" | tail -4)
curl -s "https://api.telegram.org/bot${TG_TOKEN}/sendMessage" \
  --data-urlencode "chat_id=${TG_CHAT}" \
  --data-urlencode "text=🌅 Pionex 每日健康檢查 ($(date '+%H:%M'))
${summary}" > /dev/null 2>&1

log "===== 結束 ====="
