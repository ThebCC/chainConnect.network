#!/usr/bin/env bash
# ==============================================================================
# chainConnect.network — Cross-Chain Auto-Installer for Linux & macOS (BCC & BCCX)
# Usage:
#   ./setup.sh
#   ./setup.sh --chain bcc --bootstrap
#   ./setup.sh --chain both --bootstrap
# ==============================================================================

set -euo pipefail

REPO_RAW_BASE="https://raw.githubusercontent.com/ThebCC/chainConnect.network/master"
RELEASE_BASE="https://github.com/ThebCC/chainConnect.network/releases/download/bootstrap-2026-12-13"

CHAIN=""
DO_BOOTSTRAP=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --chain)
      CHAIN="${2,,}"
      shift 2
      ;;
    --bootstrap)
      DO_BOOTSTRAP="yes"
      shift
      ;;
    --no-bootstrap)
      DO_BOOTSTRAP="no"
      shift
      ;;
    -h|--help)
      echo "Usage: $0 [--chain bcc|bccx|both] [--bootstrap|--no-bootstrap]"
      exit 0
      ;;
    *)
      echo "Unknown option: $1"
      exit 1
      ;;
  esac
done

fetch_url() {
  local url="$1"
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$url"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO- "$url"
  else
    echo "[ERROR] Neither curl nor wget is installed." >&2
    exit 1
  fi
}

download_file() {
  local url="$1"
  local dest="$2"
  if command -v curl >/dev/null 2>&1; then
    curl -fL --progress-bar "$url" -o "$dest"
  elif command -v wget >/dev/null 2>&1; then
    wget -O "$dest" "$url"
  else
    echo "[ERROR] Neither curl nor wget is installed." >&2
    exit 1
  fi
}

compute_sha256() {
  local file="$1"
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$file" | awk '{print tolower($1)}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$file" | awk '{print tolower($1)}'
  else
    echo "[ERROR] Neither sha256sum nor shasum is installed." >&2
    exit 1
  fi
}

get_data_dir() {
  local key="$1"
  if [[ "$(uname -s)" == "Darwin" ]]; then
    if [[ "$key" == "bccx" ]]; then
      echo "$HOME/Library/Application Support/BitConnectX"
    else
      echo "$HOME/Library/Application Support/BitConnect"
    fi
  else
    if [[ "$key" == "bccx" ]]; then
      echo "$HOME/.bitconnectx"
    else
      echo "$HOME/.bitconnect"
    fi
  fi
}

configure_chain() {
  local key="$1"
  local want_bootstrap="$2"
  local manifest="$3"
  local ts
  ts="$(date +%Y%m%d-%H%M%S)"

  local label conf_file port zip_name proc_pattern
  if [[ "$key" == "bccx" ]]; then
    label="BitconnectX (BCCX)"
    conf_file="bitconnectx.conf"
    port="33089"
    zip_name="bccx-bootstrap-2026-12-13.zip"
    proc_pattern="bitconnectx-qt|bitconnectxd"
  else
    label="Original BitconnectCoin (BCC)"
    conf_file="bitconnect.conf"
    port="9239"
    zip_name="bcc-bootstrap-2026-12-13.zip"
    proc_pattern="bitconnect-qt|bitconnectd"
  fi

  local data_dir
  data_dir="$(get_data_dir "$key")"

  echo "--------------------------------------------------------------"
  echo "Configuring: $label"
  echo "Target Directory: $data_dir"

  if pgrep -x "$proc_pattern" >/dev/null 2>&1; then
    echo "[ERROR] Wallet process ($proc_pattern) is currently running."
    echo "Please stop the wallet cleanly before running setup.sh."
    return 1
  fi

  mkdir -p "$data_dir"

  if [[ -f "$data_dir/wallet.dat" ]]; then
    local backup_dir="$data_dir/backups-chainconnect-$ts"
    mkdir -p "$backup_dir"
    cp -p "$data_dir/wallet.dat" "$backup_dir/wallet.dat"
    echo "  + Backed up wallet.dat -> $backup_dir/wallet.dat"
  fi

  local conf_path="$data_dir/$conf_file"
  if [[ -f "$conf_path" ]]; then
    cp -p "$conf_path" "$conf_path.bak-$ts"
    echo "  + Backed up existing $conf_file -> $conf_path.bak-$ts"
  fi

  echo "  * Fetching $conf_file and live P2P seeds..."
  local base_conf nodes_raw
  base_conf="$(fetch_url "$REPO_RAW_BASE/$conf_file")"
  nodes_raw="$(fetch_url "$REPO_RAW_BASE/p2p-seed/nodes.txt")"

  {
    printf "%s\n\n# --- Live Verified Peers (%s) ---\n" "$base_conf" "$ts"
    while IFS= read -r line; do
      line="${line#"${line%%[![:space:]]*}"}"
      line="${line%"${line##*[![:space:]]}"}"
      [[ -z "$line" || "$line" == \#* ]] && continue
      addr="${line#addnode=}"
      if [[ "$addr" == *":$port" || "$addr" != *:* ]]; then
        if ! grep -Fq "addnode=$addr" <<<"$base_conf"; then
          echo "addnode=$addr"
        fi
      fi
    done <<<"$nodes_raw"
  } > "$conf_path"

  chmod 600 "$conf_path"
  echo "  + Wrote $conf_path"

  if [[ "$want_bootstrap" == "yes" ]]; then
    if ! command -v unzip >/dev/null 2>&1; then
      echo "[ERROR] 'unzip' is required to extract bootstrap snapshots. Install unzip and re-run."
      return 1
    fi

    local expected_hash
    expected_hash="$(awk -v fn="$zip_name" '$2 == fn || $2 == "*"fn {print tolower($1); exit}' <<<"$manifest")"
    if [[ -z "$expected_hash" ]]; then
      echo "  [WARN] Could not find $zip_name in checksums.sha256; skipping bootstrap."
      return 0
    fi

    local tmp_zip
    tmp_zip="$(mktemp "/tmp/${zip_name}.XXXXXX")"
    trap 'rm -f "$tmp_zip"' RETURN

    echo "  * Downloading $zip_name from GitHub Releases..."
    download_file "$RELEASE_BASE/$zip_name" "$tmp_zip"

    echo "  * Verifying SHA-256 checksum..."
    local actual_hash
    actual_hash="$(compute_sha256 "$tmp_zip")"
    if [[ "$actual_hash" != "$expected_hash" ]]; then
      echo "  [ERROR] SHA-256 MISMATCH! Expected $expected_hash, got $actual_hash. Aborting."
      return 1
    fi
    echo "  + SHA-256 Verified: $actual_hash"

    local old_chain_dir="$data_dir/old-chain-$ts"
    local moved=0
    for sub in txleveldb blocks chainstate; do
      if [[ -d "$data_dir/$sub" ]]; then
        [[ $moved -eq 0 ]] && mkdir -p "$old_chain_dir" && moved=1
        mv "$data_dir/$sub" "$old_chain_dir/"
      fi
    done
    shopt -s nullglob
    for blk in "$data_dir"/blk*.dat; do
      [[ $moved -eq 0 ]] && mkdir -p "$old_chain_dir" && moved=1
      mv "$blk" "$old_chain_dir/"
    done
    shopt -u nullglob
    [[ $moved -eq 1 ]] && echo "  + Moved previous chain files to $old_chain_dir"

    echo "  * Extracting snapshot into $data_dir..."
    unzip -oq "$tmp_zip" -d "$data_dir"
    echo "  + Bootstrap snapshot installed cleanly!"
  fi
}

echo "=============================================================="
echo "  chainConnect.network — BCC & BCCX Node Auto-Installer"
echo "=============================================================="

if [[ -z "$CHAIN" ]]; then
  echo "Which network would you like to configure?"
  echo "  [1] Original BitconnectCoin (BCC)"
  echo "  [2] BitconnectX (BCCX)"
  echo "  [3] Both BCC and BCCX"
  read -r -p "Enter 1, 2, or 3: " choice
  case "$choice" in
    1) CHAIN="bcc" ;;
    2) CHAIN="bccx" ;;
    3) CHAIN="both" ;;
    *) echo "Invalid choice."; exit 1 ;;
  esac
fi

if [[ -z "$DO_BOOTSTRAP" ]]; then
  read -r -p "Download and verify the 2026 fast-sync bootstrap snapshot? (y/N): " bchoice
  if [[ "$bchoice" =~ ^[yY]$ ]]; then
    DO_BOOTSTRAP="yes"
  else
    DO_BOOTSTRAP="no"
  fi
fi

MANIFEST=""
if [[ "$DO_BOOTSTRAP" == "yes" ]]; then
  MANIFEST="$(fetch_url "$REPO_RAW_BASE/bootstrap-archives/checksums.sha256")"
fi

if [[ "$CHAIN" == "both" ]]; then
  configure_chain "bcc" "$DO_BOOTSTRAP" "$MANIFEST"
  configure_chain "bccx" "$DO_BOOTSTRAP" "$MANIFEST"
else
  configure_chain "$CHAIN" "$DO_BOOTSTRAP" "$MANIFEST"
fi

echo ""
echo "Done! You can now launch your wallet."