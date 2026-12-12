# Tor Overlay Relays (`overlay-relays`)

**Firewall-resistant, zero-port-forwarding P2P connectivity over Tor v3 hidden services (`.onion`) for Original BitconnectCoin (`BCC`) and BitconnectX (`BCCX`).**

---

## Why Use an Overlay Relay?

* **Bypasses CGNAT & Strict Firewalls:** Operators behind carrier-grade NAT, mobile hotspots, or locked-down routers can host reachable seed relays without opening inbound ports `9239` or `33089`.
* **Survives Dynamic IP Changes:** A Tor v3 `.onion` address is bound to a local cryptographic keypair—not an ISP IP address—so the endpoint stays permanent even when the host's clearnet IP changes.
* **Host & Client Privacy:** Neither the relay operator nor connecting wallets expose their physical IP addresses to the public mesh.

---

## For Wallet Users: Connecting Over Tor

1. Start **Tor** locally (either the background Tor service on port `9050` or **Tor Browser** on port `9150`).
2. Add the following lines to your `bitconnect.conf` or `bitconnectx.conf` (using `9150` if connecting via Tor Browser):

```ini
onion=127.0.0.1:9050
# Paste active .onion endpoints from onion-nodes.txt:
# addnode=<v3-onion-address>.onion
```

3. Restart your wallet client. If you want your wallet to connect *only* over Tor and never touch clearnet IPv4/IPv6 peers, also add:

```ini
onlynet=onion
```

---

## For Node Operators: Hosting a `.onion` Relay

1. **Install Tor:**
   * **Linux (Debian/Ubuntu):** `sudo apt install tor`
   * **Windows:** Download the [Tor Expert Bundle](https://www.torproject.org/download/tor/) and extract it (e.g., `C:\Tor\`).
2. **Configure `torrc`:** Copy [`torrc.example`](./torrc.example) settings into your `torrc` file and adjust the `HiddenServiceDir` paths for your OS.
3. **Start Tor & Read Your `.onion` Addresses:**
   * Tor automatically generates two `hostname` files inside your configured `HiddenServiceDir` folders containing your permanent `.onion` addresses for `BCC` (`9239`) and `BCCX` (`33089`).
   * **Back up both `HiddenServiceDir` folders**—they contain the private keys for your `.onion` endpoints.
4. **Enable Local Listening in Your Wallet:** Ensure `listen=1` is set in `bitconnect.conf` and `bitconnectx.conf`.
5. **List Your Relay (Optional):** Open a Pull Request adding your verified `.onion` endpoints to [`onion-nodes.txt`](./onion-nodes.txt).
