# Live Network Health & Chain-Tip Consensus Monitor (`network-status`)

**Zero-dependency network health aggregator and Markdown dashboard generator for Original BitconnectCoin (`BCC`) and BitconnectX (`BCCX`).**

Consumes anonymized P2P sweep results from [`p2p-seed/peers.json`](../p2p-seed/peers.json) and outputs:
- **[`STATUS.md`](../STATUS.md)** — Live dual-chain dashboard at repository root (chain-tip consensus, IPv4/IPv6/Tor transport breakdown, protocol version distribution, and split/stall alerts).
- **[`health.json`](./health.json)** — Static JSON feed with 30-sweep rolling history for optional consumption by **ThebCC.info Pro** and **HASHLINE** without any centralized backend server.