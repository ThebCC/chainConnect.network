# Multi-Architecture Docker Relay & Raspberry Pi Qt GUI (`docker`)

**One-command 24/7 P2P seed relays, Tor v3 `.onion` hidden services, and full Qt5 desktop GUI wallets for Original BitconnectCoin (`BCC`) and BitconnectX (`BCCX`) on `linux/amd64` and Raspberry Pi `linux/arm64`.**

---

## Features

- **Zero Consensus Changes:** Compiles directly from unmodified `bitconnectcoin-master` and `bitconnectx-master` source trees.
- **Multi-Architecture (`amd64` + Raspberry Pi `arm64`):** Builds self-contained OpenSSL `1.0.2u` and Berkeley DB `4.8.30.NC` static dependencies so both daemons and Qt5 GUI wallets compile cleanly on Raspberry Pi 3B+/4/5 and x86_64 servers.
- **Automatic First-Boot Bootstrap & `peers.dat`:** Downloads `bcc-bootstrap-2026-12-13.zip` / `bccx-bootstrap-2026-12-13.zip`, verifies SHA-256 checksums against `checksums.sha256`, and seeds `peers.dat` + `chainconnect.network`.
- **Tor v3 Hidden Services Built In:** Exposes permanent `.onion` endpoints for ports `9239` (`BCC`) and `33089` (`BCCX`) without router port forwarding.
- **Raspberry Pi & Desktop Qt5 GUI Wallets (`--profile gui`):** Launches `bitconnect-qt` (`http://localhost:6080/vnc.html`) and `bitconnectx-qt` (`http://localhost:6081/vnc.html`) in any web browser, or natively on Raspberry Pi OS Desktop via `build-pi-native.sh`.

---

## Quick Start (Docker)

1. Place `bitconnectcoin-master` and `bitconnectx-master` inside `docker/src/`:

       mkdir -p docker/src
       cp -r /path/to/bitconnectcoin-master docker/src/
       cp -r /path/to/bitconnectx-master docker/src/

2. **Start 24/7 Headless Dual-Chain Relays + Tor `.onion`:**

       cd docker
       docker compose up -d --build

3. **Start Raspberry Pi / Desktop Qt5 GUI Wallets (Browser noVNC):**

       cd docker
       docker compose --profile gui up -d

   - **Original BitconnectCoin (`BCC`) Wallet GUI:** `http://localhost:6080/vnc.html`
   - **BitconnectX (`BCCX`) Wallet GUI:** `http://localhost:6081/vnc.html`

---

## Native Raspberry Pi OS / Ubuntu Build (Without Docker)

To compile and install `bitconnectd`, `bitconnect-qt`, `bitconnectxd`, and `bitconnectx-qt` directly onto Raspberry Pi OS (64-bit) or Debian/Ubuntu desktop with desktop application menu entries:

    chmod +x docker/build-pi-native.sh
    ./docker/build-pi-native.sh ~/Desktop/bitconnectcoin-master ~/Desktop/bitconnectx-master