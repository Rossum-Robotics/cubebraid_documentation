#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd -P)
[[ $EUID != 0 ]] || { echo 'Run as the intended non-root service user'; exit 1; }
git rev-parse --is-inside-work-tree >/dev/null
git remote get-url origin
python3 -m venv .docs-venv
.docs-venv/bin/pip install -r requirements.txt -c constraints.txt
.docs-venv/bin/pip install -r admin/requirements.txt
sudo install -d -m 700 -o "$(id -un)" /var/lib/cubebraiddoc
if ! sudo test -f /etc/cubebraiddoc-admin.env; then
  SECRET=$(.docs-venv/bin/python -c 'import secrets;print(secrets.token_hex(48))')
  printf 'DOCS_SECRET=%s\nDOCS_HTTPS=1\nDOCS_BRANCH=main\n' "$SECRET" | sudo tee /etc/cubebraiddoc-admin.env >/dev/null
  sudo chmod 600 /etc/cubebraiddoc-admin.env
fi
for unit in cubebraiddoc-admin.service cubebraiddoc-sync.service cubebraiddoc-sync.timer; do
 sed -e "s|@ROOT@|$ROOT|g" -e "s|@USER@|$(id -un)|g" "deploy/$unit" | sudo tee "/etc/systemd/system/$unit" >/dev/null
done
sudo systemctl daemon-reload
echo 'Configure SSH and environment, create admin user, then start services as described in DEPLOY.md.'
