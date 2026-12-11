<div align="center">

# chainConnect.network

**Community P2P Bootstrap & Peer Discovery Endpoint for Original BitconnectCoin (`BCC`) & BitconnectX (`BCCX`)**

*Protocol-Native Peer Connectivity • Dual-Stack IPv4 / IPv6 • Pure P2P Relay*

[![Original Software](https://img.shields.io/badge/Core-bitconnectcoin-F7931A?style=flat-square)](https://github.com/bitconnectcoin)
[![Community Hub](https://img.shields.io/badge/Interface-thebcc.app-111111?style=flat-square)](https://thebcc.app)

</div>

---

### Why `chainConnect.network` Matters

In any pure peer-to-peer blockchain, a node only needs **one** honest, active connection to discover the rest of the network. Once connected, nodes automatically exchange peer addresses (`addr` gossip) and maintain their own local `peers.dat` database without further help.

However, over time, original hardcoded seed nodes go offline. When someone installs a fresh wallet, restores an old `wallet.dat`, or brings a dormant node back online with an empty or stale `peers.dat`, the client can get stuck at **`0 active connections`**—unable to sync blocks, verify history, or participate in Proof-of-Stake.

`chainConnect.network` bridges that cold-start gap:

* **Solves the Cold-Start Bottleneck:** Gives new and returning nodes an immediate, reliable entry point into the live peer mesh so `peers.dat` populates within seconds.
* **Human-Memorable & Resilient:** Replaces fragile, hard-to-remember raw IP addresses—which break whenever a host's IP rotates—with a single permanent DNS hostname (`chainconnect.network`).
* **Dual-Stack Reachability:** Resolves over both **IPv4** and **IPv6**, allowing nodes behind modern IPv6-only or CGNAT connections to reach the network cleanly.
* **Zero Centralization:** Acts strictly as an initial handshake relay, not a gatekeeper. After bootstrapping, your node talks directly to peers across the network on its own.

---

### Ready-to-Use Configuration Templates

Download the pre-configured template for your client or copy the DIY config line below into your existing configuration file:

* **[`bitconnect.conf`](./bitconnect.conf)** — Original BitconnectCoin (`BCC`)
* **[`bitconnectx.conf`](./bitconnectx.conf)** — BitconnectX (`BCCX`)

#### Default Configuration Paths

| Operating System | BitconnectCoin (`BCC`) | BitconnectX (`BCCX`) |
| :--- | :--- | :--- |
| **Windows** | `%APPDATA%\bitconnect\bitconnect.conf` | `%APPDATA%\bitconnectx\bitconnectx.conf` |
| **macOS** | `~/Library/Application Support/bitconnect/bitconnect.conf` | `~/Library/Application Support/bitconnectx/bitconnectx.conf` |
| **Linux** | `~/.bitconnect/bitconnect.conf` | `~/.bitconnectx/bitconnectx.conf` |

#### DIY `bitconnect.conf` / `bitconnectx.conf` Line

Add the following line to your local `bitconnect.conf` or `bitconnectx.conf` file and restart `bitconnect-qt` / `bitconnectx-qt` or `bitconnectd` / `bitconnectxd`:

~~~ini
addnode=chainconnect.network
~~~

---

### Live Session Commands (No Restart Required)

#### GUI Debug Console (`bitconnect-qt` / `bitconnectx-qt`)
Open **Help → Debug window → Console** and run:

~~~text
addnode "chainconnect.network" "add"
~~~

#### CLI (`bitconnect-cli` / `bitconnectx-cli`)
~~~bash
bitconnect-cli addnode "chainconnect.network" "add"
bitconnectx-cli addnode "chainconnect.network" "add"
~~~

---

### Operational Principles

* **Pure P2P Relay:** Operates strictly at the native TCP peer layer—no HTTP APIs, no tracking, and no user accounts.
* **No Guarantees or SLA:** Provided as a best-effort community network utility with no uptime promises or central authority.
* **Self-Sovereign First:** Always run your own local node, keep `wallet.dat` encrypted, and never expose JSON-RPC ports (`rpcport`) to the public internet.
