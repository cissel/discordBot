#!/bin/bash
# mm_dashboard_watchdog.sh
# Ensures python/mm_dashboard/app.py (the MM live dashboard web UI) is
# running; starts it if not. Idempotent -- safe to run on a schedule.
# Added 2026-10-30 as a cron-based equivalent to a systemd service, since
# creating a real systemd unit needs sudo not covered by the existing
# NOPASSWD grants (only `systemctl restart mm-dashboard-poller` and
# `systemctl restart discordbot` are whitelisted). Upgrade to a real
# systemd unit (template already in
# ~/.hermes/skills/data-science/trading-bot-dashboards/templates/) if/when
# sudo access is available.
REPO=/home/jhcv/discordBot
PORT=8902

if ! pgrep -f "mm_dashboard/app.py --port $PORT" > /dev/null; then
    cd "$REPO" || exit 1
    nohup "$REPO/venv/bin/python3" "$REPO/python/mm_dashboard/app.py" --port $PORT --host 0.0.0.0 \
        >> "$REPO/logs/mm_dashboard_app.log" 2>&1 &
    disown
    echo "$(date -Iseconds) restarted mm_dashboard app.py (was not running)" >> "$REPO/logs/mm_dashboard_watchdog.log"
fi
