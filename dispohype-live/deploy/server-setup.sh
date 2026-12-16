#!/bin/bash
# First-boot setup of the video server (run by EC2 user-data as root; deploy-aws.sh
# writes /opt/dispohype/.env before calling this). Safe to run again.
set -euo pipefail
APP=/opt/dispohype
cd "$APP"

if ! command -v docker >/dev/null; then
  apt-get update -y
  apt-get install -y ca-certificates curl
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -y
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
fi
systemctl enable --now docker

# Self-shutdown check every minute (see idle-shutdown.py).
cat > /etc/systemd/system/dispohype-idle.service <<UNIT
[Unit]
Description=DispoHype Live: power off when nobody is live
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 $APP/idle-shutdown.py
UNIT
cat > /etc/systemd/system/dispohype-idle.timer <<UNIT
[Unit]
Description=DispoHype Live idle check every minute
[Timer]
OnBootSec=1min
OnUnitActiveSec=1min
[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now dispohype-idle.timer

chmod 600 "$APP/.env"
docker compose --env-file "$APP/.env" up -d
echo "DispoHype video server is up."
