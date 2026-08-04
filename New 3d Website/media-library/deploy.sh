#!/usr/bin/env bash
# deploy.sh — Push media-library to VPS and restart the container
#
# Usage (from Git Bash):
#   cd "/c/Users/Filmb/sm-portfolio-site/New 3d Website/media-library"
#   bash deploy.sh
#
# Requires: ssh, scp (both included with Git Bash on Windows)

set -euo pipefail

# ── Config ────────────────────────────────────────────────────────────────────
VPS_HOST="${VPS_HOST:-YOUR_VPS_IP}"
SSH_USER="${SSH_USER:-root}"
REMOTE_DIR="${REMOTE_DIR:-/opt/media-library}"
SSH_KEY="${SSH_KEY:-$HOME/.ssh/id_rsa}"

LOCAL_SRC="$(cd "$(dirname "$0")" && pwd)"   # directory this script lives in

# ── Helpers ───────────────────────────────────────────────────────────────────
info()  { echo -e "\033[0;36m[deploy]\033[0m $*"; }
ok()    { echo -e "\033[0;32m[  ok  ]\033[0m $*"; }
err()   { echo -e "\033[0;31m[ err  ]\033[0m $*" >&2; exit 1; }

ssh_run() { ssh -i "$SSH_KEY" -o StrictHostKeyChecking=accept-new "${SSH_USER}@${VPS_HOST}" "$@"; }

# ── 1. Validate .env exists locally ──────────────────────────────────────────
if [[ ! -f "$LOCAL_SRC/.env" ]]; then
  err ".env not found. Copy .env.example → .env and fill in your secrets first."
fi

# ── 2. Ensure remote directory exists ────────────────────────────────────────
info "Creating remote directory $REMOTE_DIR …"
ssh_run "mkdir -p $REMOTE_DIR"

# ── 3. Copy source files via tar + ssh (no rsync needed) ─────────────────────
info "Syncing files to ${SSH_USER}@${VPS_HOST}:${REMOTE_DIR} …"

# Pack locally (excluding heavy/generated dirs), stream to VPS and extract
tar -czf - \
  --exclude='./node_modules' \
  --exclude='./storage' \
  --exclude='./data' \
  --exclude='./.git' \
  --exclude='./.env' \
  -C "$LOCAL_SRC" . \
  | ssh -i "$SSH_KEY" -o StrictHostKeyChecking=accept-new \
      "${SSH_USER}@${VPS_HOST}" \
      "mkdir -p $REMOTE_DIR && tar -xzf - -C $REMOTE_DIR"

ok "Files synced."

# ── 4. Copy .env (never committed, transferred separately) ────────────────────
info "Uploading .env …"
scp -i "$SSH_KEY" -o StrictHostKeyChecking=accept-new \
  "$LOCAL_SRC/.env" \
  "${SSH_USER}@${VPS_HOST}:${REMOTE_DIR}/.env"

ok ".env uploaded."

# ── 5. Build + restart on VPS ────────────────────────────────────────────────
info "Building image and restarting service on VPS …"
ssh_run "
  set -e
  cd $REMOTE_DIR

  # Pull any new base image layers
  docker compose pull --quiet 2>/dev/null || true

  # Build and (re)start detached
  docker compose up -d --build --remove-orphans

  # Brief wait then health check
  sleep 3
  docker compose ps
"

ok "media-library is up at https://media.smccabe-marketing.com"
