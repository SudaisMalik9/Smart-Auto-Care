# Smart Auto Care - One-Click Free Public Demo Launcher
# Starts Django Backend (8000), Django Web Portal (8001), and two FREE
# Cloudflare Quick Tunnels (HTTPS) so ANY phone on 4G/5G or any Wi-Fi
# can connect with ZERO USB cable, ZERO same Wi-Fi, and ZERO paid accounts.

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RepoRoot "backend"
$WebDir = Join-Path $RepoRoot "web"
$PythonExe = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not (Test-Path $PythonExe)) {
    Write-Host "[ERROR] Backend virtual environment not found at: $PythonExe" -ForegroundColor Red
    Write-Host "Create it first: cd backend && python -m venv .venv && .venv\Scripts\pip install -r requirements.txt"
    exit 1
}

$CloudflaredCmd = Get-Command cloudflared -ErrorAction SilentlyContinue
if (-not $CloudflaredCmd) {
    $FallbackPaths = @(
        "C:\Program Files (x86)\cloudflared\cloudflared.exe",
        "C:\Program Files\cloudflared\cloudflared.exe"
    )
    foreach ($p in $FallbackPaths) {
        if (Test-Path $p) {
            $CloudflaredExe = $p
            break
        }
    }
} else {
    $CloudflaredExe = $CloudflaredCmd.Source
}

if (-not $CloudflaredExe) {
    Write-Host "[ERROR] cloudflared is not installed." -ForegroundColor Red
    Write-Host "Install it free with: winget install Cloudflare.cloudflared" -ForegroundColor Yellow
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

Remove-Item $BackendLog, $BackendErr, $WebLog, $WebErr, $TunnelApiLog, $TunnelWebLog -Force -ErrorAction SilentlyContinue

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
Write-Host "[1/4] Checking database migrations..." -ForegroundColor Yellow
Push-Location $BackendDir
& $PythonExe manage.py migrate --noinput | Out-Host
Pop-Location

# Configure tunnel-friendly environment variables for child processes only
$env:ALLOWED_HOSTS = "localhost,127.0.0.1,.trycloudflare.com"
$env:DJANGO_ALLOWED_HOSTS = "localhost,127.0.0.1,.trycloudflare.com"
$env:CSRF_TRUSTED_ORIGINS = "https://*.trycloudflare.com"
$env:ALLOW_CLOUDFLARE_TUNNEL = "true"
$env:BACKEND_API_URL = "http://127.0.0.1:8000/api/"

$Procs = @()

try {
    Write-Host "[2/4] Starting Django Backend on http://127.0.0.1:8000 ..." -ForegroundColor Yellow
    $BackendProc = Start-Process -FilePath $PythonExe `
        -ArgumentList "manage.py", "runserver", "127.0.0.1:8000", "--noreload" `
        -WorkingDirectory $BackendDir `
        -WindowStyle Hidden `
        -RedirectStandardOutput $BackendLog `
        -RedirectStandardError $BackendErr `
        -PassThru
    $Procs += $BackendProc

    Write-Host "[3/4] Starting Django Web Portal on http://127.0.0.1:8001 ..." -ForegroundColor Yellow
    $WebProc = Start-Process -FilePath $PythonExe `
        -ArgumentList "manage.py", "runserver", "127.0.0.1:8001", "--noreload" `
        -WorkingDirectory $WebDir `
        -WindowStyle Hidden `
        -RedirectStandardOutput $WebLog `
        -RedirectStandardError $WebErr `
        -PassThru
    $Procs += $WebProc

    Start-Sleep -Seconds 2

    Write-Host "[4/4] Opening FREE Cloudflare HTTPS Tunnels (no account, no same Wi-Fi, no USB)..." -ForegroundColor Yellow
    $ApiTunnelProc = Start-Process -FilePath $CloudflaredExe `
        -ArgumentList "tunnel", "--url", "http://127.0.0.1:8000", "--no-autoupdate" `
        -WindowStyle Hidden `
        -RedirectStandardError $TunnelApiLog `
        -PassThru
    $Procs += $ApiTunnelProc

    $WebTunnelProc = Start-Process -FilePath $CloudflaredExe `
        -ArgumentList "tunnel", "--url", "http://127.0.0.1:8001", "--no-autoupdate" `
        -WindowStyle Hidden `
        -RedirectStandardError $TunnelWebLog `
        -PassThru
    $Procs += $WebTunnelProc

    $ApiUrl = $null
    $WebUrl = $null
    $Regex = "https://[a-z0-9-]+\.trycloudflare\.com"

    for ($i = 0; $i -lt 45; $i++) {
        Start-Sleep -Seconds 1
        if (-not $ApiUrl -and (Test-Path $TunnelApiLog)) {
            $m = Select-String -Path $TunnelApiLog -Pattern $Regex -AllMatches -ErrorAction SilentlyContinue
            if ($m) { $ApiUrl = $m.Matches[0].Value }
        }
        if (-not $WebUrl -and (Test-Path $TunnelWebLog)) {
            $m = Select-String -Path $TunnelWebLog -Pattern $Regex -AllMatches -ErrorAction SilentlyContinue
            if ($m) { $WebUrl = $m.Matches[0].Value }
        }
        if ($ApiUrl -and $WebUrl) { break }
    }

    if (-not $ApiUrl -or -not $WebUrl) {
        Write-Host "[ERROR] Could not acquire Cloudflare tunnel URLs within 45s. Check internet connection and logs in $LogDir" -ForegroundColor Red
        exit 1
    }

    $MobileApiUrl = "$ApiUrl/api/"
    $PublicWebLoginUrl = "$WebUrl/login/"

    try {
        Set-Clipboard -Value $MobileApiUrl
        $CopiedNote = "(Copied to clipboard!)"
    } catch {
        $CopiedNote = ""
    }

    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "  SMART AUTO CARE - PUBLIC SERVERS ARE LIVE!" -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host ""
    Write-Host "  Mobile App Server URL (paste in App Server Settings):" -ForegroundColor White
    Write-Host "    $MobileApiUrl  $CopiedNote" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "  Public Web Portal (Admin / Workshop / Branch Manager):" -ForegroundColor White
    Write-Host "    $PublicWebLoginUrl" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "  Local Laptop URLs:" -ForegroundColor Gray
    Write-Host "    Backend: http://127.0.0.1:8000/api/" -ForegroundColor Gray
    Write-Host "    Web:     http://127.0.0.1:8001/login/" -ForegroundColor Gray
    Write-Host ""
    Write-Host "  Works on ANY phone over 4G/5G or any Wi-Fi - NO USB needed!" -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "  Keep this window open while testing." -ForegroundColor Yellow
    Write-Host "  Press ENTER to stop all servers and tunnels cleanly..." -ForegroundColor Yellow
    Write-Host ""

    Read-Host | Out-Null
}
finally {
    Write-Host "Stopping Smart Auto Care servers and Cloudflare tunnels..." -ForegroundColor Yellow
    foreach ($proc in $Procs) {
        if ($proc -and -not $proc.HasExited) {
            Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
        }
    }
    Write-Host "All servers stopped cleanly." -ForegroundColor Green
}
