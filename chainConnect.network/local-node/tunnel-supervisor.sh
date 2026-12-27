#!/usr/bin/env bash
set -euo pipefail

RELAY_HOST="${1:?Usage: $0 <host> <user> <key_path>}"
RELAY_USER="${2:?Usage: $0 <host> <user> <key_path>}"
KEY_PATH="${3:?Usage: $0 <host> <user> <key_path>}"
DELAY=5
MAX_DELAY=60

while true; do
  echo "[$(date -u +%FT%TZ)] Starting SSH -R tunnel to ${RELAY_USER}@${RELAY_HOST}..."
  if ssh -N -T     -o BatchMode=yes     -o ConnectTimeout=15     -o ServerAliveInterval=30     -o ServerAliveCountMax=3     -o ExitOnForwardFailure=yes     -i "$KEY_PATH"     -R "0.0.0.0:9239:127.0.0.1:9239"     -R "0.0.0.0:33089:127.0.0.1:33089"     "${RELAY_USER}@${RELAY_HOST}"; then
    DELAY=5
  else
    echo "[$(date -u +%FT%TZ)] Tunnel dropped; retrying in ${DELAY}s..." >&2
    sleep "$DELAY"
    DELAY=$(( DELAY * 2 ))
    if [ "$DELAY" -gt "$MAX_DELAY" ]; then
      DELAY="$MAX_DELAY"
    fi
  fi
done
