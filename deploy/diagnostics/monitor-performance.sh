#!/usr/bin/env bash
set -Eeuo pipefail

# Monitoraggio leggero e persistente della VM ControlloAccessi.
# Uso: ./monitor-performance.sh [intervallo_secondi] [directory_output]
INTERVAL="${1:-60}"
OUT_DIR="${2:-/var/log/controlloaccessi/performance}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
HOST="${MONITOR_HOST:-http://127.0.0.1:8000}"

if ! [[ "$INTERVAL" =~ ^[0-9]+$ ]] || (( INTERVAL < 10 )); then
    echo "Intervallo non valido: usare almeno 10 secondi." >&2
    exit 2
fi
mkdir -p "$OUT_DIR"
exec 9>"$OUT_DIR/.monitor.lock"
flock -n 9 || { echo "Un monitoraggio è già in esecuzione in $OUT_DIR." >&2; exit 1; }
trap 'rm -f "$OUT_DIR/.monitor.tmp"' EXIT INT TERM
command -v gzip >/dev/null || { echo "gzip non disponibile." >&2; exit 1; }
command -v curl >/dev/null || { echo "curl non disponibile." >&2; exit 1; }

header() {
    local file="$1"
    [[ -s "$file" ]] || printf 'timestamp;load1;load5;load15;mem_available_mb;swap_used_mb;disk_used_pct;disk_iowait_pct;disk_util_pct;disk_await_ms;django_http;django_seconds;postgres_active;gunicorn_workers;nginx_connections\n' >> "$file"
}
number_or_zero() { [[ "$1" =~ ^[0-9]+([.][0-9]+)?$ ]] && printf '%s' "$1" || printf '0'; }

sample() {
    local now load load5 load15 mem swap disk_used iowait util await http seconds pg_active workers nginx_conn
    now="$(date --iso-8601=seconds)"
    load="$(awk '{print $1}' /proc/loadavg)"; load5="$(awk '{print $2}' /proc/loadavg)"; load15="$(awk '{print $3}' /proc/loadavg)"
    mem="$(awk '/MemAvailable:/ {printf "%.0f", $2/1024}' /proc/meminfo)"
    swap="$(awk '/SwapTotal:/ {t=$2} /SwapFree:/ {f=$2} END {printf "%.0f", (t-f)/1024}' /proc/meminfo)"
    disk_used="$(df -P / | awk 'NR==2 {gsub("%","",$5); print $5}')"
    iowait="$(vmstat 1 2 | awk 'NR==4 {print $16}')"; util=0; await=0
    if command -v iostat >/dev/null; then
        local io rawait wwait
        io="$(iostat -dx 1 1 2>/dev/null | awk '$1=="dm-0" || $1=="sda" {row=$0} END {print row}')"
        if [[ -n "$io" ]]; then
            rawait="$(awk '{print $6}' <<< "$io")"; wwait="$(awk '{print $10}' <<< "$io")"
            await="$(awk -v r="$(number_or_zero "$rawait")" -v w="$(number_or_zero "$wwait")" 'BEGIN {print r+w}')"
            util="$(awk '{print $(NF)}' <<< "$io")"
        fi
    fi
    http="$(curl -sS --max-time 10 -o /dev/null -w '%{http_code}' "$HOST/dashboard/" 2>/dev/null || echo 000)"
    seconds="$(curl -sS --max-time 10 -o /dev/null -w '%{time_total}' "$HOST/dashboard/" 2>/dev/null || echo 99)"
    pg_active="$(sudo -n -u postgres psql -Atc "SELECT count(*) FROM pg_stat_activity WHERE state <> 'idle';" 2>/dev/null || echo -1)"
    workers="$(pgrep -fc 'gunicorn.*ControlloAccessi' || true)"
    nginx_conn="$(ss -Htan 2>/dev/null | awk '$4 ~ /:80$|:443$/ {n++} END {print n+0}')"
    printf '%s;%s;%s;%s;%s;%s;%s;%s;%s;%s;%s;%s;%s;%s;%s\n' "$now" "$load" "$load5" "$load15" "$mem" "$swap" "$disk_used" "$(number_or_zero "$iowait")" "$(number_or_zero "$util")" "$(number_or_zero "$await")" "$http" "$seconds" "$(number_or_zero "$pg_active")" "$workers" "$nginx_conn"
}

rotate() {
    find "$OUT_DIR" -maxdepth 1 -type f -name 'performance-*.csv' -mtime +0 -exec gzip -9 -f {} \; 2>/dev/null || true
    find "$OUT_DIR" -maxdepth 1 -type f \( -name 'performance-*.csv.gz' -o -name 'performance-*.csv' \) -mtime "+$RETENTION_DAYS" -delete
}

echo "Monitoraggio attivo: intervallo ${INTERVAL}s, output $OUT_DIR, conservazione ${RETENTION_DAYS} giorni."
while :; do
    day="$(date +%Y-%m-%d)"; file="$OUT_DIR/performance-$day.csv"
    header "$file"; sample >> "$file"; rotate; sleep "$INTERVAL"
done
