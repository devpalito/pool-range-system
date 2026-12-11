#!/usr/bin/env bash
# run_2h.sh — pool-range-system 2-hour check
# Runs: fetch_data_v2.py -> make_charts.py -> check_2h.py
# Quote/monitor-only. Never executes swaps.
#
# Manual:
#   chmod +x run_2h.sh
#   ./run_2h.sh
#
# Cron (every 2h):
#   0 */2 * * * /home/YOU/pool-range-system/run_2h.sh >> /home/YOU/pool-range-system/logs/cron.log 2>&1
# Replace /home/YOU/pool-range-system with output of: pwd
# Test first with: */5 * * * * ... then switch to 0 */2 * * *
#
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

mkdir -p logs data charts

PYTHON="${PYTHON:-python3}"
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "[run_2h] ERROR: $PYTHON not found. Set PYTHON=/usr/bin/python3 or fix PATH." >&2
  exit 1
fi

LOG="logs/cron.log"
STAMP="$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
START_LINE="$(wc -l < "$LOG")"
echo "===== $STAMP run_2h start (dir=$SCRIPT_DIR, python=$PYTHON) =====" | tee -a "$LOG"

FAIL=0

echo "--- [1/3] fetch_data_v2.py ---" | tee -a "$LOG"
if "$PYTHON" fetch_data_v2.py 2>&1 | tee -a "$LOG"; then
  echo "[run_2h] fetch OK" | tee -a "$LOG"
else
  echo "[run_2h] fetch FAILED (continuing to charts/check with cached data)" | tee -a "$LOG"
  FAIL=1
fi

echo "--- [2/3] make_charts.py ---" | tee -a "$LOG"
if "$PYTHON" make_charts.py 2>&1 | tee -a "$LOG"; then
  echo "[run_2h] charts OK" | tee -a "$LOG"
else
  echo "[run_2h] charts FAILED" | tee -a "$LOG"
  FAIL=1
fi

echo "--- [3/3] check_2h.py ---" | tee -a "$LOG"
if "$PYTHON" check_2h.py 2>&1 | tee -a "$LOG"; then
  echo "[run_2h] check OK" | tee -a "$LOG"
else
  echo "[run_2h] check FAILED" | tee -a "$LOG"
  FAIL=1
fi

if tail -n "+$((START_LINE + 1))" "$LOG" | grep -q "REPOSITION"; then
  echo "[run_2h] NOTE: REPOSITION found in log — review manually. System never moves funds." | tee -a "$LOG"
fi

echo "===== $STAMP run_2h done exit=$FAIL =====" | tee -a "$LOG"
exit $FAIL
