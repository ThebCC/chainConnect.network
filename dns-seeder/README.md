# DNS Seeder (`dns-seeder`)

**Zero-dependency UDP DNS seed server and `chainparams.cpp` integration guide for Original BitconnectCoin (`BCC`) and BitconnectX (`BCCX`).**

---

## How It Works

* **Backed by Live Crawler Data:** Reads verified online clearnet IPv4/IPv6 nodes directly from [`../p2p-seed/nodes.json`](../p2p-seed/nodes.json) (ignoring `.onion` and private/loopback addresses).
* **Subdomain Routing:**
  * `seed.chainconnect.network` — Returns verified online nodes across the mesh.
  * `bcc.seed.chainconnect.network` — Filters for Original BitconnectCoin (`BCC`, port `9239`) peers.
  * `bccx.seed.chainconnect.network` — Filters for BitconnectX (`BCCX`, port `33089`) peers.
* **Pure Python Standard Library:** Requires Python 3.9+ with zero third-party packages.

---

## Running the DNS Seeder

### 1. Local Test (Non-Root Port `5353`)
```bash
python3 seeder.py --host 127.0.0.1 --port 5353
```

Query it with `dig` or `nslookup`:
```bash
dig @127.0.0.1 -p 5353 bcc.seed.chainconnect.network A +short
```

### 2. Production Deployment (UDP Port `53`)
Point an `NS` record (e.g., `seed.chainconnect.network -> ns1.chainconnect.network`) at your VPS IP and run:
```bash
sudo python3 seeder.py --host 0.0.0.0 --port 53 --ttl 60
```

---

## Wallet Source Integration (`chainparams.cpp`)

If compiling or maintaining an updated `bitconnectd` / `bitconnect-qt` wallet binary, add `chainConnect.network` to `vSeeds` inside `src/chainparams.cpp` so fresh wallets discover peers automatically without editing `.conf` files:

```cpp
// Original BitconnectCoin (BCC — Port 9239)
vSeeds.push_back(CDNSSeedData("chainconnect.network", "bcc.seed.chainconnect.network"));

// BitconnectX (BCCX — Port 33089)
vSeeds.push_back(CDNSSeedData("chainconnect.network", "bccx.seed.chainconnect.network"));
```
