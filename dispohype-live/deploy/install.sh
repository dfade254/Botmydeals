#!/usr/bin/env bash
# One-time setup on a fresh Ubuntu 22.04/24.04 server (AWS EC2, Lightsail, Hetzner, DigitalOcean, …).
# Usage (as a sudo user, inside dispohype-live/deploy):  ./install.sh live.dispohype.com
set -euo pipefail
DOMAIN="${1:-}"
[ -n "$DOMAIN" ] || { echo "usage: ./install.sh your.domain.com"; exit 1; }
cd "$(dirname "$0")"

if ! command -v docker >/dev/null; then
  echo "== Installing Docker"
  sudo apt-get update -y
  sudo apt-get install -y ca-certificates curl
  sudo install -m 0755 -d /etc/apt/keyrings
  sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
    | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
  sudo apt-get update -y
  sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
fi

echo "== Firewall"
sudo apt-get install -y ufw >/dev/null
sudo ufw allow 22/tcp            # SSH
sudo ufw allow 80/tcp            # HTTPS certificate challenge + redirect
sudo ufw allow 443/tcp           # HTTPS: SDK, tokens, chat, LiveKit signalling
sudo ufw allow 7881/tcp          # WebRTC TCP fallback
sudo ufw allow 3478/udp          # TURN
sudo ufw allow 50000:60000/udp   # WebRTC media
sudo ufw allow 30000:40000/udp   # TURN relay
sudo ufw --force enable

if [ ! -f .env ]; then
  echo "== Creating .env with fresh secrets"
  rnd() { openssl rand -base64 48 | tr -dc 'A-Za-z0-9' | head -c "$1"; }
  sed -e "s|^DOMAIN=.*|DOMAIN=$DOMAIN|" \
      -e "s|^LIVEKIT_API_KEY=.*|LIVEKIT_API_KEY=API$(rnd 12)|" \
      -e "s|^LIVEKIT_API_SECRET=.*|LIVEKIT_API_SECRET=$(rnd 48)|" \
      -e "s|^BUBBLE_SHARED_SECRET=.*|BUBBLE_SHARED_SECRET=$(rnd 40)|" \
      -e "s|^DEMO_PASSCODE=.*|DEMO_PASSCODE=$(rnd 8)|" .env.example > .env
  chmod 600 .env
fi

echo "== Starting"
sudo docker compose up -d --build
sleep 5
sudo docker compose ps
echo
echo "Done. Check: https://$DOMAIN/api/health"
echo "Bubble shared secret and demo passcode are in $(pwd)/.env  (sudo cat .env)"
