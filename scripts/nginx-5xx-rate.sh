#!/bin/bash
set -euo pipefail

LOG_FILE="${1:-/var/log/nginx/access.log}"
LINES="${LINES:-1000}"
THRESHOLD="${THRESHOLD:-0.05}"

if [ ! -f "$LOG_FILE" ]; then
  echo "Log file not found: $LOG_FILE"
  exit 1
fi

TOTAL=$(tail -n "$LINES" "$LOG_FILE" | wc -l | tr -d ' ')
if [ "$TOTAL" -eq 0 ]; then
  echo "No log entries to analyze"
  exit 0
fi

ERRORS=$(tail -n "$LINES" "$LOG_FILE" | awk '$9 ~ /^5/ {count++} END {print count+0}')
RATE=$(awk -v e="$ERRORS" -v t="$TOTAL" 'BEGIN { printf "%.6f", (t==0 ? 0 : e/t) }')
PERCENT=$(awk -v r="$RATE" 'BEGIN { printf "%.2f", r*100 }')

echo "5xx_rate=${RATE} errors=${ERRORS} total=${TOTAL} percent=${PERCENT}%"

if awk -v r="$RATE" -v t="$THRESHOLD" 'BEGIN { exit !(r > t) }'; then
  echo "ALERT: 5xx rate above threshold (${THRESHOLD})"
  exit 2
fi
