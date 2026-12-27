# Architecture

```text
[External Peers / Light Nodes / DApps]
                  |
        (IPv4 A record / NAT64)
                  v
   [chainconnect.network VPS - TCP Relay]
   - firewalld rate limits
   - nftables per-IP concurrency & rate caps
   - NO blockchain daemons, NO wallet keys
                  |
         SSH Reverse Tunnel (-R)
                  v
   [Local Seed Laptop - Private / NAT]
   - BCC  daemon/Qt (127.0.0.1:9239)
   - BCCX daemon/Qt (127.0.0.1:33089)
   - RPC bound strictly to 127.0.0.1
```
