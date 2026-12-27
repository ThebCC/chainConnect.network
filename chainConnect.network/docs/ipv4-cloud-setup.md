# IPv4-First Cloud Setup (Vendor-Neutral)

Any free-tier, low-cost VPS, or bare-metal Linux host works as long as you control ingress rules and public IPv4 routing.

1. **Provider Ingress / Security List**
   - `TCP 22` (restrict to admin IP if possible)
   - `TCP 9239` from `0.0.0.0/0` (BCC)
   - `TCP 33089` from `0.0.0.0/0` (BCCX)
   - `ICMP` Type 3 (Path MTU Discovery)
2. **DNS**
   - `A` record for `chainconnect.network` (or your own subdomain) -> VPS public IPv4.
   - Leave `AAAA` out until the VNIC actually has a global IPv6 address and dual-stack sockets are confirmed.
3. **Host Guardrails**
   - Run `relay-vm/firewalld-setup.sh`.
   - Load `relay-vm/nftables-guard.conf`.
4. **Verify**
   - Run `relay-vm/verify-relay.sh`.
