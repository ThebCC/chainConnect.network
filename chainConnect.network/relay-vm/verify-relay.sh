#!/usr/bin/env bash
set -euo pipefail

echo "== Listeners =="
ss -tlnp | grep -E ':(9239|33089)\b' || true

echo "== Active Relay Sockets =="
ss -tn | grep -E ':(9239|33089)\b' || true

echo "== Stranger Watch (excluding local/loopback) =="
ss -tn | grep -E ':(9239|33089)\b' | grep -vE '127\.0\.0\.1|::1' || true

echo "== IPv6 Status (informational only) =="
ip -6 addr show scope global || true
