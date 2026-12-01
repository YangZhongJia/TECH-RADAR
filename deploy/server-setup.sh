#!/usr/bin/env bash
# First-time deploy on a fresh Linux server (Ubuntu 22.04/24.04, Debian 12).
# Run from the repo root:  bash deploy/server-setup.sh
#
# It installs Docker Engine + compose plugin, opens the firewall for HTTP(S),
# and stops there: building images and starting containers stays a separate,
# reviewable step (deploy/release.sh).
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "run with sudo: sudo bash deploy/server-setup.sh" >&2
  exit 1
fi

. /etc/os-release
if [[ "${ID}" != "ubuntu" && "${ID}" != "debian" ]]; then
  echo "this script targets Ubuntu/Debian; detected ${ID}" >&2
  exit 1
fi

echo "==> installing docker engine + compose plugin"
apt-get update -qq
apt-get install -y -qq ca-certificates curl gnupg ufw
install -m 0755 -d /etc/apt/keyrings
curl -fsSL "https://download.docker.com/linux/${ID}/gpg" -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
cat > /etc/apt/sources.list.d/docker.list <<EOF
deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/${ID} ${VERSION_CODENAME} stable
EOF
apt-get update -qq
apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

systemctl enable --now docker
echo "docker: $(docker --version)"
echo "compose: $(docker compose version)"

echo "==> firewall: allow SSH + HTTP + HTTPS"
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable
ufw status

echo "==> docker disk guard (avoid a full disk killing Postgres)"
cat > /etc/docker/daemon.json <<'EOF'
{
  "log-driver": "json-file",
  "log-opts": { "max-size": "10m", "max-file": "3" }
}
EOF
systemctl restart docker

cat <<'MSG'

Server is ready. Next:
  1. copy the project to /opt/techradar (rsync/scp, excluding node_modules/.venv)
  2. cd /opt/techradar && cp .env.example .env && edit .env
  3. sudo bash deploy/release.sh
MSG
