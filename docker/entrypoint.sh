#!/usr/bin/env bash
set -euo pipefail

CHAIN="${CHAIN:-bcc}"
MODE="${MODE:-daemon}"
AUTO_BOOTSTRAP="${AUTO_BOOTSTRAP:-1}"
TOR_PROXY="${TOR_PROXY:-tor:9050}"
PUBLIC_OPT_IN="${PUBLIC_OPT_IN:-0}"
VNC_PORT="${VNC_PORT:-6080}"

RELEASE_BASE="https://github.com/ThebCC/chainConnect.network/releases/download/bootstrap-2026-12-13"
RAW_BASE="https://raw.githubusercontent.com/ThebCC/chainConnect.network/master"

if [[ "${CHAIN,,}" == "bccx" ]]; then
  DATA_DIR="/data/.bitconnectx"
  CONF_FILE="${DATA_DIR}/bitconnectx.conf"
  DAEMON_BIN="bitconnectxd"
  QT_BIN="bitconnectx-qt"
  P2P_PORT="33089"
  BOOT_ZIP="bccx-bootstrap-2026-12-13.zip"
  BOOT_SHA="8eb7040f9c6f31b4a8334544b5afacf7517a4cd54c3c15b3f0d5e21eaa5fc17d"
  PEERS_URL="${RAW_BASE}/p2p-seed/peers-bccx.dat"
else
  DATA_DIR="/data/.bitconnect"
  CONF_FILE="${DATA_DIR}/bitconnect.conf"
  DAEMON_BIN="bitconnectd"
  QT_BIN="bitconnect-qt"
  P2P_PORT="9239"
  BOOT_ZIP="bcc-bootstrap-2026-12-13.zip"
  BOOT_SHA="a7c91dccdbdd88d9bdced12e9dc5f780c185db3f5b049bfb2488a7de40433906"
  PEERS_URL="${RAW_BASE}/p2p-seed/peers-bcc.dat"
fi

mkdir -p "${DATA_DIR}"

# 1. Seed default config (zero RPC exposed by default)
if [[ ! -f "${CONF_FILE}" ]]; then
  cat > "${CONF_FILE}" <<EOF
listen=1
port=${P2P_PORT}
addnode=chainconnect.network
EOF
  if [[ -n "${TOR_PROXY}" ]]; then
    echo "onion=${TOR_PROXY}" >> "${CONF_FILE}"
  fi
  if [[ "${PUBLIC_OPT_IN}" == "1" ]]; then
    echo "uacomment=chainconnect-public" >> "${CONF_FILE}"
  fi
fi

# 2. Pre-seed binary peers.dat on first boot if absent
if [[ ! -f "${DATA_DIR}/peers.dat" ]]; then
  curl -fsSL "${PEERS_URL}" -o "${DATA_DIR}/peers.dat" || true
fi

# 3. SHA-256 verified fast-sync bootstrap restoration on first boot
if [[ "${AUTO_BOOTSTRAP}" == "1" && ! -f "${DATA_DIR}/blk0001.dat" && ! -d "${DATA_DIR}/blocks" ]]; then
  echo "[chainConnect] Downloading verified ${BOOT_ZIP}..."
  TMP_ZIP="/tmp/${BOOT_ZIP}"
  if curl -fL "${RELEASE_BASE}/${BOOT_ZIP}" -o "${TMP_ZIP}"; then
    ACTUAL_SHA="$(sha256sum "${TMP_ZIP}" | awk '{print $1}')"
    if [[ "${ACTUAL_SHA}" == "${BOOT_SHA}" ]]; then
      echo "[chainConnect] SHA-256 verified (${ACTUAL_SHA}). Extracting into ${DATA_DIR}..."
      unzip -q -o "${TMP_ZIP}" -d "${DATA_DIR}"
    else
      echo "[chainConnect] WARNING: Checksum mismatch (${ACTUAL_SHA} != ${BOOT_SHA}); skipping bootstrap."
    fi
    rm -f "${TMP_ZIP}"
  fi
fi

# 4. Launch Qt Desktop GUI (native X11 if DISPLAY mounted, else Xvfb + noVNC browser desktop)
if [[ "${MODE,,}" == "gui" ]]; then
  if [[ -z "${DISPLAY:-}" ]]; then
    export DISPLAY=:99
    Xvfb :99 -screen 0 1280x800x24 -ac +extension GLX +render -noreset &
    sleep 1
    openbox &
    x11vnc -display :99 -nopw -forever -shared -rfbport 5900 -bg
    websockify --web=/usr/share/novnc/ "${VNC_PORT}" localhost:5900 &
    echo "[chainConnect] ${QT_BIN} Web GUI live at http://localhost:${VNC_PORT}/vnc.html"
  fi
  exec "${QT_BIN}" -datadir="${DATA_DIR}"
fi

echo "[chainConnect] Starting ${DAEMON_BIN} on P2P port ${P2P_PORT}..."
exec "${DAEMON_BIN}" -datadir="${DATA_DIR}" -printtoconsole