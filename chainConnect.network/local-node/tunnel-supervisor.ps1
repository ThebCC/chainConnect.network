param(
  [Parameter(Mandatory = $true)][string]$RelayHost,
  [Parameter(Mandatory = $true)][string]$RelayUser,
  [Parameter(Mandatory = $true)][string]$KeyPath,
  [string]$BccLocalHost = "127.0.0.1",
  [string]$BccxLocalHost = "127.0.0.1",
  [int]$RetryDelaySec = 5,
  [int]$MaxRetryDelaySec = 60
)

$delay = $RetryDelaySec
while ($true) {
  $ts = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
  Write-Host "[$ts] Starting SSH -R tunnel to ${RelayUser}@${RelayHost} (9239, 33089)..."

  ssh -N -T `
    -o BatchMode=yes `
    -o ConnectTimeout=15 `
    -o ServerAliveInterval=30 `
    -o ServerAliveCountMax=3 `
    -o ExitOnForwardFailure=yes `
    -i $KeyPath `
    -R "0.0.0.0:9239:${BccLocalHost}:9239" `
    -R "0.0.0.0:33089:${BccxLocalHost}:33089" `
    "${RelayUser}@${RelayHost}"

  $exitCode = $LASTEXITCODE
  $tsEnd = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
  Write-Warning "[$tsEnd] Tunnel exited (code=$exitCode). Reconnecting in ${delay}s..."
  Start-Sleep -Seconds $delay
  $delay = [Math]::Min($MaxRetryDelaySec, $delay * 2)
  if ($exitCode -eq 0) { $delay = $RetryDelaySec }
}
