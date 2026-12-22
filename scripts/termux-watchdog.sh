#!/data/data/com.termux/files/usr/bin/bash
# Запуск бота 0x00 SPACE на Termux с автоперезапуском при падении.
# Использование: scripts/termux-watchdog.sh [пауза_перед_перезапуском_сек]
set -u

PAUSE="${1:-10}"
SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$SCRIPT_DIR" || exit 1

if [ -x "$SCRIPT_DIR/venv/bin/python" ]; then
    PYTHON="$SCRIPT_DIR/venv/bin/python"
else
    PYTHON="python"
fi

if command -v termux-wake-lock >/dev/null 2>&1; then
    termux-wake-lock
fi

child=0
stop_requested=0

cleanup() {
    stop_requested=1
    if [ "$child" -ne 0 ] && kill -0 "$child" 2>/dev/null; then
        kill -TERM "$child" 2>/dev/null || true
        wait "$child" 2>/dev/null || true
    fi
    if command -v termux-wake-unlock >/dev/null 2>&1; then
        termux-wake-unlock >/dev/null 2>&1 || true
    fi
    exit 0
}
trap cleanup INT TERM

while [ "$stop_requested" -eq 0 ]; do
    printf '[watchdog] %s запуск bot.py\n' "$(date '+%Y-%m-%d %H:%M:%S')"
    "$PYTHON" bot.py &
    child=$!
    wait "$child"
    code=$?
    child=0
    if [ "$stop_requested" -ne 0 ]; then
        break
    fi
    printf '[watchdog] %s bot.py завершился с кодом %s, перезапуск через %s с\n' \
        "$(date '+%Y-%m-%d %H:%M:%S')" "$code" "$PAUSE"
    sleep "$PAUSE"
done
