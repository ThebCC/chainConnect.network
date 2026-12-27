# sshd Relay Notes

- Enable `GatewayPorts clientspecified` (or `yes`) in `/etc/ssh/sshd_config` if binding `0.0.0.0:<port>` on the relay.
- Keep `AllowTcpForwarding yes` for the relay user; disable shell/agent bloat where not needed.
- Reload `sshd` after edits and confirm listeners with `ss -tlnp`.
