#!/usr/bin/env bash
# vps_setup.sh — deploy pool-range-system on a fresh Ubuntu 22.04/24.04 VPS
# Runs 24/7 via cron (2h checks + daily report) + optional systemd alert server.
# Usage:
#   git clone <your-private-repo-url> pool-range-system && cd pool-range-system
#   chmod +x vps_setup.sh run_2h.sh
#   ./vps_setup.sh
# Then edit .env (nano .env) with your keys — never commit it.
set -u

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
PYTHON="${PYTHON:-python3}"

echo "==> [1/5] system packages"
sudo apt-get update -y
sudo apt-get install -y python3 python3-pip python3-venv git cron curl ufw

echo "==> [2/5] python deps"
"$PYTHON" -m pip install --upgrade pip
"$PYTHON" -m pip install matplotlib

echo "==> [3/5] folders + env template"
mkdir -p "$REPO_DIR/logs" "$REPO_DIR/data" "$REPO_DIR/charts" "$REPO_DIR/reports"
if [ ! -f "$REPO_DIR/.env" ]; then
  cp "$REPO_DIR/.env.example" "$REPO_DIR/.env"
  echo "Created .env from .env.example — EDIT IT NOW: nano $REPO_DIR/.env"
else
  echo ".env already exists — leaving untouched"
fi
chmod +x "$REPO_DIR/run_2h.sh"

echo "==> [4/5] smoke test (public fallback works without keys)"
"$PYTHON" "$REPO_DIR/check_2h.py" || echo "check_2h had errors — check network"

echo "==> [5/5] cron (every 2h + daily 07:30)"
CRON1="0 */2 * * * $REPO_DIR/run_2h.sh >> $REPO_DIR/logs/cron.log 2>&1"
CRON2="30 7 * * * cd $REPO_DIR && /usr/bin/python3 make_daily_report.py >> $REPO_DIR/logs/cron.log 2>&1"
( crontab -l 2>/dev/null | grep -v "run_2h.sh" | grep -v "make_daily_report.py"; echo "$CRON1"; echo "$CRON2" ) | crontab -
echo "Installed:"
crontab -l | grep -E "run_2h|make_daily"

echo ""
echo "Next steps:"
echo "  1) nano $REPO_DIR/.env   # fill WALLET_ADDRESS + UNISWAP_API_KEY (never commit)"
echo "  2) $REPO_DIR/run_2h.sh && tail -30 $REPO_DIR/logs/cron.log"
echo "  3) Optional TradingView alerts: sudo cp $REPO_DIR/systemd/pool-alert.service /etc/systemd/system/ && sudo systemctl enable --now pool-alert"
echo "  4) Optional firewall: sudo ufw allow OpenSSH && sudo ufw --force enable"
echo "Done."
