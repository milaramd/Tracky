#!/bin/bash
# Run once, here: makes the server put every image published from main live. Asks for the sudo password.
set -euo pipefail
cd "$(dirname "$0")"
host=marcel@sofreg.it port=10960

ssh -p "$port" "$host" mkdir -p tracky
scp -P "$port" tracky-deploy tracky-deploy.service tracky-deploy.timer "$host:tracky/"
ssh -t -p "$port" "$host" 'cd tracky && sudo bash -c "
  set -e
  install -m 755 tracky-deploy /usr/local/bin/
  install -m 644 tracky-deploy.service tracky-deploy.timer /etc/systemd/system/
  systemctl daemon-reload
  systemctl start tracky-deploy || { journalctl -u tracky-deploy -n 30 --no-pager; exit 1; }
  systemctl enable --now tracky-deploy.timer
  curl -sf http://127.0.0.1:8046/healthz && echo \" Tracky is up and updates itself from now on\""'
