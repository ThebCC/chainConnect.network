#!/usr/bin/env bash
set -euo pipefail

RELAY_HOST="${1:?Usage: $0 <host> <user> <key_path>}"
RELAY_USER="${2:?Usage: $0 <host> <user> <key_path>}"
KEY_PATH="${3:?Usage: $0 <host> <user> <key_path>}"

exec ssh -N -T \
  -o ServerAliveInterval=30 \
  -o ServerAliveCountMax=3 \
  -o ExitOnForwardFailure=yes \
  -i "$KEY_PATH" \
  -R "0.0.0.0:9239:127.0.0.1:9239" \
  -R "0.0.0.0:33089:127.0.0.1:33089" \
  "${RELAY_USER}@${RELAY_HOST}"
