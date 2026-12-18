#!/usr/bin/env bash
set -euo pipefail

# chainConnect.network - Multi-Architecture Release Packager & Pi Installer Bundle
# Builds ready-to-run Raspberry Pi (linux/arm64) & Linux (linux/amd64) release bundles
# containing bitconnect-qt, bitconnectd, bitconnectx-qt, bitconnectxd + 1-click Pi installer.
# Zero consensus changes. Zero hard forks. Zero RPC required.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
OUT_DIR="${REPO_ROOT}/dist-releases"
VERSION="${VERSION:-1.0.7}"

if [[ ! -d "${SCRIPT_DIR}/src/bitconnectcoin-master" || ! -d "${SCRIPT_DIR}/src/bitconnectx-master" ]]; then
  echo "[!] Place bitconnectcoin-master and bitconnectx-master inside docker/src/ first."
  exit 1
fi

# Stage build context into native Linux /tmp for 10x faster Docker context loading on WSL2
FAST_CTX="/tmp/chainconnect-docker-ctx"
rm -rf "${FAST_CTX}" "${OUT_DIR}"
mkdir -p "${FAST_CTX}" "${OUT_DIR}"
tar -C "${SCRIPT_DIR}" -cf - . | tar -C "${FAST_CTX}" -xf -

for ARCH in arm64 amd64; do
  PLATFORM="linux/${ARCH}"
  STAGE_DIR="/tmp/chainconnect-stage-${ARCH}"
  rm -rf "${STAGE_DIR}"
  mkdir -p "${STAGE_DIR}"

  echo "[*] Building multi-arch binaries for ${PLATFORM}..."
  docker buildx build \
    --progress=plain \
    --build-arg "BUILD_ARCH=${ARCH}" \
    --target export-binaries \
    --output "type=local,dest=${STAGE_DIR}" \
    -f "${FAST_CTX}/Dockerfile" \
    "${FAST_CTX}"

  for CHAIN in bcc bccx; do
    if [[ "${CHAIN}" == "bcc" ]]; then
      TITLE="Original BitconnectCoin (BCC)"
      PKG_NAME="BCC-v${VERSION}-raspberrypi-${ARCH}"
      [[ "${ARCH}" == "amd64" ]] && PKG_NAME="BCC-v${VERSION}-linux-amd64"
      BIN_QT="bitconnect-qt"
      BIN_D="bitconnectd"
      CONF_NAME="bitconnect.conf"
      DATA_SUB=".bitconnect"
      PEERS_FILE="peers-bcc.dat"
    else
      TITLE="BitconnectX (BCCX)"
      PKG_NAME="BCCX-v${VERSION}-raspberrypi-${ARCH}"
      [[ "${ARCH}" == "amd64" ]] && PKG_NAME="BCCX-v${VERSION}-linux-amd64"
      BIN_QT="bitconnectx-qt"
      BIN_D="bitconnectxd"
      CONF_NAME="bitconnectx.conf"
      DATA_SUB=".bitconnectx"
      PEERS_FILE="peers-bccx.dat"
    fi

    BUNDLE_DIR="/tmp/${PKG_NAME}"
    rm -rf "${BUNDLE_DIR}"
    mkdir -p "${BUNDLE_DIR}"
    cp "${STAGE_DIR}/${BIN_QT}" "${STAGE_DIR}/${BIN_D}" "${BUNDLE_DIR}/"
    if [[ -f "${REPO_ROOT}/p2p-seed/${PEERS_FILE}" ]]; then
      cp "${REPO_ROOT}/p2p-seed/${PEERS_FILE}" "${BUNDLE_DIR}/peers.dat"
    fi
    chmod +x "${BUNDLE_DIR}/${BIN_QT}" "${BUNDLE_DIR}/${BIN_D}"

    cat > "${BUNDLE_DIR}/install-pi.sh" <<EOF
#!/usr/bin/env bash
set -euo pipefail
DIR="\$(cd "\$(dirname "\${BASH_SOURCE[0]}")" && pwd)"
echo "[*] Installing ${TITLE} (v${VERSION}) for ${ARCH}..."
sudo apt-get update && sudo apt-get install -y --no-install-recommends \\
  libboost-system1.74.0 libboost-filesystem1.74.0 libboost-program-options1.74.0 \\
  libboost-thread1.74.0 libboost-chrono1.74.0 libqrencode4 \\
  libqt5widgets5 libqt5gui5 libqt5core5a libqt5network5 libqt5dbus5
sudo install -m 0755 "\${DIR}/${BIN_QT}" "/usr/local/bin/${BIN_QT}"
sudo install -m 0755 "\${DIR}/${BIN_D}" "/usr/local/bin/${BIN_D}"

DATA_DIR="\${HOME}/${DATA_SUB}"
mkdir -p "\${DATA_DIR}"
if [[ ! -f "\${DATA_DIR}/${CONF_NAME}" ]]; then
  printf "listen=1\naddnode=chainconnect.network\n" > "\${DATA_DIR}/${CONF_NAME}"
fi
if [[ -f "\${DIR}/peers.dat" && ! -f "\${DATA_DIR}/peers.dat" ]]; then
  cp "\${DIR}/peers.dat" "\${DATA_DIR}/peers.dat"
fi

mkdir -p "\${HOME}/.local/share/applications"
cat > "\${HOME}/.local/share/applications/${BIN_QT}.desktop" <<DESKTOP
[Desktop Entry]
Name=${TITLE}
Comment=${TITLE} P2P Desktop Wallet
Exec=/usr/local/bin/${BIN_QT}
Terminal=false
Type=Application
Categories=Network;
DESKTOP

echo "[+] Installed! Launch '${TITLE}' from your Pi Start Menu -> Internet or run '${BIN_QT}'."
EOF
    chmod +x "${BUNDLE_DIR}/install-pi.sh"

    cat > "${BUNDLE_DIR}/README.txt" <<EOF
${TITLE} - v${VERSION} (${ARCH})
Built via chainConnect.network (Zero Consensus Changes / Zero Hard Forks / Zero RPC)

Quick Install on Raspberry Pi OS (64-bit) / Debian / Ubuntu:
  chmod +x install-pi.sh
  ./install-pi.sh

Launch Desktop GUI Wallet:
  ${BIN_QT}

Launch Headless Node Daemon:
  ${BIN_D} -daemon
EOF

    tar -czf "${OUT_DIR}/${PKG_NAME}.tar.gz" -C "/tmp" "${PKG_NAME}"
    rm -rf "${BUNDLE_DIR}"
  done

  rm -rf "${STAGE_DIR}"
done

rm -rf "${FAST_CTX}"
cd "${OUT_DIR}"
sha256sum *.tar.gz > SHA256SUMS.txt
echo "[+] All Raspberry Pi (arm64) & Linux (amd64) release archives ready in ${OUT_DIR}:"
cat SHA256SUMS.txt