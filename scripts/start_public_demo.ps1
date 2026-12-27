# Smart Auto Care - One-Click Free Public Demo Launcher
# Starts Django Backend (8000), Django Web Portal (8001), and two FREE
# HTTPS tunnels (Cloudflare Quick Tunnel with automatic localhost.run SSH
# fallback if trycloudflare.com is blocked/throttled by your ISP).
# Automatically publishes the live tunnel URL to the permanent Smart Auto Care
# discovery Gist so the mobile APK connects automatically with ZERO pasting!

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RepoRoot "backend"
$WebDir = Join-Path $RepoRoot "web"
$PythonExe = Join-Path $BackendDir ".venv\Scripts\python.exe"
$DiscoveryGistId = if ($env:SMART_AUTO_CARE_GIST_ID) { $env:SMART_AUTO_CARE_GIST_ID } else { "19c44e2b1b25d051af1a83b0c62afbf4" }
$DiscoveryGistFile = "smart_auto_care_live_server.json"

if (-not (Test-Path $PythonExe)) {
    Write-Host "[ERROR] Backend virtual environment not found at: $PythonExe" -ForegroundColor Red
    Write-Host "Create it first: cd backend && python -m venv .venv && .venv\Scripts\pip install -r requirements.txt"
    exit 1
}

$CloudflaredExe = $null
$CloudflaredCmd = Get-Command cloudflared -ErrorAction SilentlyContinue
if ($CloudflaredCmd) {
    $CloudflaredExe = $CloudflaredCmd.Source
} else {
    foreach ($p in @(
        "C:\Program Files (x86)\cloudflared\cloudflared.exe",
        "C:\Program Files\cloudflared\cloudflared.exe"
    )) {
        if (Test-Path $p) {
            $CloudflaredExe = $p
            break
        }
    }
}

$SshExe = $null
$SshCmd = Get-Command ssh -ErrorAction SilentlyContinue
if ($SshCmd) {
    $SshExe = $SshCmd.Source
} elseif (Test-Path "C:\Windows\System32\OpenSSH\ssh.exe") {
    $SshExe = "C:\Windows\System32\OpenSSH\ssh.exe"
}

if (-not $CloudflaredExe -and -not $SshExe) {
    Write-Host "[ERROR] Neither cloudflared nor OpenSSH (ssh.exe) was found." -ForegroundColor Red
    Write-Host "Install cloudflared free with: winget install Cloudflare.cloudflared" -ForegroundColor Yellow
    exit 1
}

$LogDir = Join-Path $RepoRoot "scripts\.tunnel_logs"
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

$BackendLog = Join-Path $LogDir "backend.log"
$BackendErr = Join-Path $LogDir "backend.err.log"
$WebLog = Join-Path $LogDir "web.log"
$WebErr = Join-Path $LogDir "web.err.log"
$TunnelApiLog = Join-Path $LogDir "tunnel_api.log"
$TunnelWebLog = Join-Path $LogDir "tunnel_web.log"
$TunnelApiErr = Join-Path $LogDir "tunnel_api.err.log"
$TunnelWebErr = Join-Path $LogDir "tunnel_web.err.log"
$LiveConfigFile = Join-Path $LogDir $DiscoveryGistFile

Remove-Item $BackendLog, $BackendErr, $WebLog, $WebErr, $TunnelApiLog, $TunnelWebLog, $TunnelApiErr, $TunnelWebErr -Force -ErrorAction SilentlyContinue

# Free ports 8000 / 8001 if an earlier local demo server is still running
foreach ($port in @(8000, 8001)) {
    $listeners = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    foreach ($conn in $listeners) {
        if ($conn.OwningProcess -gt 0) {
            Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
        }
    }
}

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  Smart Auto Care - Starting Public Demo Stack (FREE)..." -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# Apply any pending migrations cleanly
Write-Host "[1/5] Checking database migrations..." -ForegroundColor Yellow
Push-Location $BackendDir
& $PythonExe manage.py migrate --noinput | Out-Host
Pop-Location

# Configure tunnel-friendly environment variables for child processes only
$env:ALLOWED_HOSTS = "localhost,127.0.0.1,.trycloudflare.com,.lhr.life"
$env:DJANGO_ALLOWED_HOSTS = "localhost,127.0.0.1,.trycloudflare.com,.lhr.life"
$env:CSRF_TRUSTED_ORIGINS = "https://*.trycloudflare.com,https://*.lhr.life,https://*.app.lhr.life"
$env:ALLOW_CLOUDFLARE_TUNNEL = "true"
$env:ALLOW_PUBLIC_TUNNEL = "true"
$env:BACKEND_API_URL = "http://127.0.0.1:8000/api/"

$Procs = @()
$TunnelProcs = @()

function Stop-ProcessList {
    param([array]$List)
    foreach ($proc in $List) {
        if ($proc -and -not $proc.HasExited) {
            Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
        }
    }
}

try {
    Write-Host "[2/5] Starting Django Backend on http://127.0.0.1:8000 ..." -ForegroundColor Yellow
    $BackendProc = Start-Process -FilePath $PythonExe `
        -ArgumentList "manage.py", "runserver", "127.0.0.1:8000", "--noreload" `
        -WorkingDirectory $BackendDir `
        -WindowStyle Hidden `
        -RedirectStandardOutput $BackendLog `
        -RedirectStandardError $BackendErr `
        -PassThru
    $Procs += $BackendProc

    Write-Host "[3/5] Starting Django Web Portal on http://127.0.0.1:8001 ..." -ForegroundColor Yellow
    $WebProc = Start-Process -FilePath $PythonExe `
        -ArgumentList "manage.py", "runserver", "127.0.0.1:8001", "--noreload" `
        -WorkingDirectory $WebDir `
        -WindowStyle Hidden `
        -RedirectStandardOutput $WebLog `
        -RedirectStandardError $WebErr `
        -PassThru
    $Procs += $WebProc

    Start-Sleep -Seconds 2

    $ApiUrl = $null
    $WebUrl = $null
    $TunnelProvider = $null

    # Provider 1: Cloudflare Quick Tunnels (try first if installed)
    if ($CloudflaredExe) {
        Write-Host "[4/5] Opening FREE Cloudflare HTTPS Tunnels..." -ForegroundColor Yellow
        $ApiTunnelProc = Start-Process -FilePath $CloudflaredExe `
            -ArgumentList "tunnel", "--url", "http://127.0.0.1:8000", "--no-autoupdate" `
            -WindowStyle Hidden `
            -RedirectStandardError $TunnelApiLog `
            -PassThru
        $WebTunnelProc = Start-Process -FilePath $CloudflaredExe `
            -ArgumentList "tunnel", "--url", "http://127.0.0.1:8001", "--no-autoupdate" `
            -WindowStyle Hidden `
            -RedirectStandardError $TunnelWebLog `
            -PassThru
        $TunnelProcs = @($ApiTunnelProc, $WebTunnelProc)

        $CfRegex = "https://[a-z0-9-]+\.trycloudflare\.com"
        for ($i = 0; $i -lt 15; $i++) {
            Start-Sleep -Seconds 1
            if (-not $ApiUrl -and (Test-Path $TunnelApiLog)) {
                $m = Select-String -Path $TunnelApiLog -Pattern $CfRegex -AllMatches -ErrorAction SilentlyContinue
                if ($m) { $ApiUrl = $m.Matches[0].Value }
            }
            if (-not $WebUrl -and (Test-Path $TunnelWebLog)) {
                $m = Select-String -Path $TunnelWebLog -Pattern $CfRegex -AllMatches -ErrorAction SilentlyContinue
                if ($m) { $WebUrl = $m.Matches[0].Value }
            }
            if ($ApiUrl -and $WebUrl) {
                $TunnelProvider = "Cloudflare Quick Tunnel"
                break
            }
            if ($ApiTunnelProc.HasExited -or $WebTunnelProc.HasExited) {
                break
            }
        }

        if (-not ($ApiUrl -and $WebUrl)) {
            Write-Host "  Cloudflare Quick Tunnel timed out on this network; switching to free localhost.run HTTPS fallback..." -ForegroundColor Yellow
            Stop-ProcessList -List $TunnelProcs
            $TunnelProcs = @()
            $ApiUrl = $null
            $WebUrl = $null
            Remove-Item $TunnelApiLog, $TunnelWebLog, $TunnelApiErr, $TunnelWebErr -Force -ErrorAction SilentlyContinue
        }
    }

    # Provider 2: localhost.run SSH HTTPS Tunnel fallback (zero install, zero account)
    if ((-not $ApiUrl -or -not $WebUrl) -and $SshExe) {
        Write-Host "[4/5] Opening FREE localhost.run HTTPS Tunnels (via built-in SSH)..." -ForegroundColor Yellow
        $ApiTunnelProc = Start-Process -FilePath $SshExe `
            -ArgumentList "-T", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=NUL", "-o", "ServerAliveInterval=30", "-o", "ExitOnForwardFailure=yes", "-R", "80:127.0.0.1:8000", "nokey@localhost.run" `
            -WindowStyle Hidden `
            -RedirectStandardOutput $TunnelApiLog `
            -RedirectStandardError $TunnelApiErr `
            -PassThru
        $WebTunnelProc = Start-Process -FilePath $SshExe `
            -ArgumentList "-T", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=NUL", "-o", "ServerAliveInterval=30", "-o", "ExitOnForwardFailure=yes", "-R", "80:127.0.0.1:8001", "nokey@localhost.run" `
            -WindowStyle Hidden `
            -RedirectStandardOutput $TunnelWebLog `
            -RedirectStandardError $TunnelWebErr `
            -PassThru
        $TunnelProcs = @($ApiTunnelProc, $WebTunnelProc)

        $LhrRegex = "https://[a-z0-9.-]+\.lhr\.life"
        for ($i = 0; $i -lt 25; $i++) {
            Start-Sleep -Seconds 1
            if (-not $ApiUrl -and (Test-Path $TunnelApiLog)) {
                $m = Select-String -Path $TunnelApiLog -Pattern $LhrRegex -AllMatches -ErrorAction SilentlyContinue
                if ($m) { $ApiUrl = $m.Matches[0].Value }
            }
            if (-not $WebUrl -and (Test-Path $TunnelWebLog)) {
                $m = Select-String -Path $TunnelWebLog -Pattern $LhrRegex -AllMatches -ErrorAction SilentlyContinue
                if ($m) { $WebUrl = $m.Matches[0].Value }
            }
            if ($ApiUrl -and $WebUrl) {
                $TunnelProvider = "localhost.run (SSH HTTPS)"
                break
            }
        }
    }

    $Procs += $TunnelProcs

    if (-not $ApiUrl -or -not $WebUrl) {
        Write-Host "[ERROR] Could not acquire public tunnel URLs. Check internet connection and logs in $LogDir" -ForegroundColor Red
        exit 1
    }

    $MobileApiUrl = "$ApiUrl/api/"
    $PublicWebLoginUrl = "$WebUrl/login/"

    # Publish the live URL to the permanent discovery Gist so mobile apps auto-connect without pasting
    $AutoSyncStatus = "Skipped (gh CLI not signed in - paste URL manually in app Server URL)"
    Write-Host "[5/5] Publishing live URL for automatic mobile app sync..." -ForegroundColor Yellow
    $Payload = [ordered]@{
        api_url    = $MobileApiUrl
        web_url    = $PublicWebLoginUrl
        provider   = $TunnelProvider
        updated_at = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    } | ConvertTo-Json
    [System.IO.File]::WriteAllText($LiveConfigFile, $Payload, (New-Object System.Text.UTF8Encoding($false)))

    $GhCmd = Get-Command gh -ErrorAction SilentlyContinue
    if ($GhCmd -and $DiscoveryGistId) {
        try {
            & $GhCmd.Source gist edit $DiscoveryGistId -f $DiscoveryGistFile $LiveConfigFile 2>&1 | Out-Null
            if ($LASTEXITCODE -eq 0) {
                $AutoSyncStatus = "ACTIVE - Mobile app will connect automatically (NO URL pasting needed!)"
            }
        } catch {
            # Non-fatal; fallback to manual paste
        }
    }

    try {
        Set-Clipboard -Value $MobileApiUrl
        $CopiedNote = "(Copied to clipboard!)"
    } catch {
        $CopiedNote = ""
    }

    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "  SMART AUTO CARE - PUBLIC SERVERS ARE LIVE!" -ForegroundColor Green
    Write-Host "  Tunnel Provider: $TunnelProvider" -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host ""
    Write-Host "  Mobile Auto-Sync: $AutoSyncStatus" -ForegroundColor Green
    Write-Host ""
    Write-Host "  Mobile App Backend URL (backup if entering manually):" -ForegroundColor White
    Write-Host "    $MobileApiUrl  $CopiedNote" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "  Public Web Portal (Admin / Workshop / Branch Manager):" -ForegroundColor White
    Write-Host "    $PublicWebLoginUrl" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "  Local Laptop URLs:" -ForegroundColor Gray
    Write-Host "    Backend: http://127.0.0.1:8000/api/" -ForegroundColor Gray
    Write-Host "    Web:     http://127.0.0.1:8001/login/" -ForegroundColor Gray
    Write-Host ""
    Write-Host "  Works on ANY phone over 4G/5G or any Wi-Fi - NO USB, NO pasting!" -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "  Keep this window open while testing." -ForegroundColor Yellow
    Write-Host "  Press ENTER to stop all servers and tunnels cleanly..." -ForegroundColor Yellow
    Write-Host ""

    Read-Host | Out-Null
}
finally {
    Write-Host "Stopping Smart Auto Care servers and public tunnels..." -ForegroundColor Yellow
    Stop-ProcessList -List $TunnelProcs
    Stop-ProcessList -List $Procs
    Write-Host "All servers stopped cleanly." -ForegroundColor Green
}
