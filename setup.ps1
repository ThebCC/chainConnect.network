<#
.SYNOPSIS
    chainConnect.network — Cross-Chain Auto-Installer for Windows (BCC & BCCX)
.DESCRIPTION
    Configures Original BitconnectCoin (BCC) and/or BitconnectX (BCCX) with live P2P seeds,
    backs up existing configs/wallets, and optionally downloads + verifies the 2026 bootstrap snapshot.
.EXAMPLE
    .\setup.ps1
    .\setup.ps1 -Chain bcc -Bootstrap
    .\setup.ps1 -Chain both -Bootstrap
#>

[CmdletBinding()]
param(
    [ValidateSet("bcc", "bccx", "both", "")]
    [string]$Chain = "",
    [switch]$Bootstrap,
    [switch]$NoBootstrap
)

$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$RepoRawBase = "https://raw.githubusercontent.com/ThebCC/chainConnect.network/master"
$ReleaseBase = "https://github.com/ThebCC/chainConnect.network/releases/download/bootstrap-2026-12-13"

$Chains = @{
    "bcc" = @{
        Name         = "Original BitconnectCoin (BCC)"
        DirName      = "BitConnect"
        ConfFile     = "bitconnect.conf"
        Port         = "9239"
        Processes    = @("bitconnect-qt", "bitconnectd")
        BootstrapZip = "bcc-bootstrap-2026-12-13.zip"
    }
    "bccx" = @{
        Name         = "BitconnectX (BCCX)"
        DirName      = "BitConnectX"
        ConfFile     = "bitconnectx.conf"
        Port         = "33089"
        Processes    = @("bitconnectx-qt", "bitconnectxd")
        BootstrapZip = "bccx-bootstrap-2026-12-13.zip"
    }
}

function Write-Banner {
    Write-Host ""
    Write-Host "==============================================================" -ForegroundColor DarkYellow
    Write-Host "  chainConnect.network — BCC & BCCX Node Auto-Installer" -ForegroundColor Yellow
    Write-Host "==============================================================" -ForegroundColor DarkYellow
    Write-Host ""
}

function Test-WalletRunning {
    param([string[]]$ProcessNames)
    foreach ($proc in $ProcessNames) {
        if (Get-Process -Name $proc -ErrorAction SilentlyContinue) {
            return $proc
        }
    }
    return $null
}

function Get-VerifiedChecksum {
    param([string]$ManifestText, [string]$FileName)
    foreach ($line in ($ManifestText -split "`r?`n")) {
        $trimmed = $line.Trim()
        if ($trimmed -match "^([a-fA-F0-9]{64})\s+\*?$([regex]::Escape($FileName))$") {
            return $matches[1].ToLower()
        }
    }
    return $null
}

function Install-ChainConfig {
    param(
        [string]$ChainKey,
        [bool]$DoBootstrap,
        [string]$ChecksumsManifest
    )

    $cfg = $Chains[$ChainKey]
    $dataDir = Join-Path $env:APPDATA $cfg.DirName
    $timestamp = Get-Date -Format "yyyyMMdd-HHmmss"

    Write-Host "--------------------------------------------------------------" -ForegroundColor DarkGray
    Write-Host "Configuring $($cfg.Name)" -ForegroundColor Cyan
    Write-Host "Target Directory: $dataDir" -ForegroundColor Gray

    $running = Test-WalletRunning -ProcessNames $cfg.Processes
    if ($running) {
        Write-Host "[ERROR] '$running.exe' is currently running!" -ForegroundColor Red
        Write-Host "Please close your wallet cleanly and re-run setup.ps1." -ForegroundColor Red
        return
    }

    if (-not (Test-Path $dataDir)) {
        New-Item -ItemType Directory -Path $dataDir -Force | Out-Null
        Write-Host "  + Created data directory: $dataDir" -ForegroundColor Green
    }

    $lockFile = Join-Path $dataDir ".lock"
    if (Test-Path $lockFile) {
        try {
            $fs = [System.IO.File]::Open($lockFile, 'Open', 'ReadWrite', 'None')
            $fs.Close()
        } catch {
            Write-Host "[ERROR] Active .lock file in $dataDir. Ensure the wallet is closed." -ForegroundColor Red
            return
        }
    }

    # Backup existing wallet.dat (safety precaution, never modified)
    $walletPath = Join-Path $dataDir "wallet.dat"
    if (Test-Path $walletPath) {
        $backupDir = Join-Path $dataDir "backups-chainconnect-$timestamp"
        New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
        Copy-Item -Path $walletPath -Destination (Join-Path $backupDir "wallet.dat") -Force
        Write-Host "  + Backed up wallet.dat -> $backupDir\wallet.dat" -ForegroundColor Green
    }

    # Backup existing .conf if present
    $confPath = Join-Path $dataDir $cfg.ConfFile
    if (Test-Path $confPath) {
        $confBackup = "$confPath.bak-$timestamp"
        Copy-Item -Path $confPath -Destination $confBackup -Force
        Write-Host "  + Backed up existing $($cfg.ConfFile) -> $confBackup" -ForegroundColor Yellow
    }

    # Fetch base .conf and live nodes.txt
    Write-Host "  * Fetching $($cfg.ConfFile) and live P2P seeds from GitHub..." -ForegroundColor Gray
    $baseConf = (Invoke-WebRequest -Uri "$RepoRawBase/$($cfg.ConfFile)" -UseBasicParsing).Content
    $nodesRaw = (Invoke-WebRequest -Uri "$RepoRawBase/p2p-seed/nodes.txt" -UseBasicParsing).Content

    $existingNodes = @{}
    foreach ($line in ($baseConf -split "`r?`n")) {
        if ($line -match "^\s*addnode=(.+)$") {
            $existingNodes[$matches[1].Trim()] = $true
        }
    }

    $liveNodes = New-Object System.Collections.Generic.List[string]
    foreach ($line in ($nodesRaw -split "`r?`n")) {
        $t = $line.Trim()
        if (-not $t -or $t.StartsWith("#")) { continue }
        $addr = $t -replace "^addnode=", ""
        if ($addr -match ":$($cfg.Port)$" -or $addr -notmatch ":\d+$") {
            if (-not $existingNodes.ContainsKey($addr)) {
                $existingNodes[$addr] = $true
                $liveNodes.Add("addnode=$addr")
            }
        }
    }

    $finalConf = $baseConf.TrimEnd() + "`r`n`r`n# --- Live Verified Peers ($timestamp) ---`r`n"
    if ($liveNodes.Count -gt 0) {
        $finalConf += ($liveNodes -join "`r`n") + "`r`n"
    }

    Set-Content -Path $confPath -Value $finalConf -Encoding ASCII
    Write-Host "  + Wrote $($cfg.ConfFile) (+$($liveNodes.Count) live peers)" -ForegroundColor Green

    if ($DoBootstrap) {
        $zipName = $cfg.BootstrapZip
        $expectedHash = Get-VerifiedChecksum -ManifestText $ChecksumsManifest -FileName $zipName
        if (-not $expectedHash) {
            Write-Host "  [WARN] Could not find $zipName in checksums.sha256; skipping bootstrap." -ForegroundColor Yellow
            return
        }

        $tempZip = Join-Path $env:TEMP $zipName
        $downloadUrl = "$ReleaseBase/$zipName"
        Write-Host "  * Downloading $zipName from GitHub Releases (this may take a minute)..." -ForegroundColor Cyan
        Invoke-WebRequest -Uri $downloadUrl -OutFile $tempZip -UseBasicParsing

        Write-Host "  * Verifying SHA-256 checksum..." -ForegroundColor Gray
        $actualHash = (Get-FileHash -Path $tempZip -Algorithm SHA256).Hash.ToLower()
        if ($actualHash -ne $expectedHash) {
            Remove-Item -Path $tempZip -Force -ErrorAction SilentlyContinue
            Write-Host "  [ERROR] SHA-256 MISMATCH! Expected $expectedHash, got $actualHash. Aborting extraction." -ForegroundColor Red
            return
        }
        Write-Host "  + SHA-256 Verified: $actualHash" -ForegroundColor Green

        $oldChainBackup = Join-Path $dataDir "old-chain-$timestamp"
        $movedAny = $false
        foreach ($item in @("txleveldb", "blocks", "chainstate")) {
            $p = Join-Path $dataDir $item
            if (Test-Path $p) {
                if (-not $movedAny) { New-Item -ItemType Directory -Path $oldChainBackup -Force | Out-Null; $movedAny = $true }
                Move-Item -Path $p -Destination $oldChainBackup -Force
            }
        }
        Get-ChildItem -Path $dataDir -Filter "blk*.dat" -ErrorAction SilentlyContinue | ForEach-Object {
            if (-not $movedAny) { New-Item -ItemType Directory -Path $oldChainBackup -Force | Out-Null; $movedAny = $true }
            Move-Item -Path $_.FullName -Destination $oldChainBackup -Force
        }
        if ($movedAny) {
            Write-Host "  + Moved previous chain files to $oldChainBackup" -ForegroundColor Yellow
        }

        Write-Host "  * Extracting snapshot into $dataDir..." -ForegroundColor Gray
        Expand-Archive -Path $tempZip -DestinationPath $dataDir -Force
        Remove-Item -Path $tempZip -Force -ErrorAction SilentlyContinue
        Write-Host "  + Bootstrap snapshot installed cleanly!" -ForegroundColor Green
    }
}

Write-Banner

if (-not $Chain) {
    Write-Host "Which network would you like to configure?"
    Write-Host "  [1] Original BitconnectCoin (BCC)"
    Write-Host "  [2] BitconnectX (BCCX)"
    Write-Host "  [3] Both BCC and BCCX"
    $choice = Read-Host "Enter 1, 2, or 3"
    switch ($choice.Trim()) {
        "1" { $Chain = "bcc" }
        "2" { $Chain = "bccx" }
        "3" { $Chain = "both" }
        default { Write-Host "Invalid choice. Exiting." -ForegroundColor Red; exit 1 }
    }
}

$useBootstrap = $false
if ($Bootstrap) {
    $useBootstrap = $true
} elseif (-not $NoBootstrap) {
    $bChoice = Read-Host "Download and verify the 2026 fast-sync bootstrap snapshot? (y/N)"
    if ($bChoice.Trim() -match "^[yY]") {
        $useBootstrap = $true
    }
}

$manifest = ""
if ($useBootstrap) {
    $manifest = (Invoke-WebRequest -Uri "$RepoRawBase/bootstrap-archives/checksums.sha256" -UseBasicParsing).Content
}

$targets = if ($Chain -eq "both") { @("bcc", "bccx") } else { @($Chain) }
foreach ($t in $targets) {
    Install-ChainConfig -ChainKey $t -DoBootstrap $useBootstrap -ChecksumsManifest $manifest
}

Write-Host ""
Write-Host "Done! You can now launch your wallet." -ForegroundColor Green