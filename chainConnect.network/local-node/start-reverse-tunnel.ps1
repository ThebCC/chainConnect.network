param(
  [Parameter(Mandatory = $true)][string]$RelayHost,
  [Parameter(Mandatory = $true)][string]$RelayUser,
  [Parameter(Mandatory = $true)][string]$KeyPath,
  [string]$BccLocalHost = "127.0.0.1",
  [string]$BccxLocalHost = "127.0.0.1"
)

ssh -N -T `
  -o ServerAliveInterval=30 `
  -o ServerAliveCountMax=3 `
  -o ExitOnForwardFailure=yes `
  -i $KeyPath `
  -R "0.0.0.0:9239:${BccLocalHost}:9239" `
  -R "0.0.0.0:33089:${BccxLocalHost}:33089" `
  "${RelayUser}@${RelayHost}"
