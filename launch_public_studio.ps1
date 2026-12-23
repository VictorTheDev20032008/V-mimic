# V-Mimic Studio v7.2 — 1-Click Public HTTPS Launcher (Cloudflare Quick Tunnel · 0 USD · 30 FPS)
# Không cần tạo tài khoản, không cần thẻ tín dụng, hoạt động với cả Browser Webcam trên Laptop & Điện thoại!
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$Root = $PSScriptRoot
Set-Location -LiteralPath $Root

$Port = 8000
$LocalUrl = "http://127.0.0.1:$Port"

Write-Host ""
Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host "  V-Mimic Studio v7.2 — 1-Click Public HTTPS Launcher (30 FPS)" -ForegroundColor Cyan
Write-Host "  0 USD | Khong can tai khoan | Browser Webcam HTTPS hoat dong!" -ForegroundColor Cyan
Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host ""

# 1. Xac dinh Python venv
$VenvPy = Join-Path $Root ".venv\Scripts\python.exe"
if (Test-Path -LiteralPath $VenvPy) {
    $PyExe = $VenvPy
} else {
    $PyCmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $PyCmd) {
        Write-Host "[LOI] Khong tim thay Python (.venv\Scripts\python.exe hoac python tren PATH)." -ForegroundColor Red
        exit 1
    }
    $PyExe = $PyCmd.Source
}

# 2. Dam bao cloudflared.exe san sang (tu tai 1 lan duy nhat tu Cloudflare GitHub chinh chu)
$ToolsDir = Join-Path $Root "tools"
$LocalCf = Join-Path $ToolsDir "cloudflared.exe"
$CfCmd = Get-Command cloudflared -ErrorAction SilentlyContinue

if ($CfCmd) {
    $CfExe = $CfCmd.Source
} elseif (Test-Path -LiteralPath $LocalCf) {
    $CfExe = $LocalCf
} else {
    Write-Host "[1/3] Dang tai Cloudflare Tunnel chinh chu (~35 MB, chi tai 1 lan)..." -ForegroundColor Yellow
    New-Item -ItemType Directory -Path $ToolsDir -Force | Out-Null
    $CfUrl = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri $CfUrl -OutFile $LocalCf -UseBasicParsing
    $CfExe = $LocalCf
    Write-Host "      -> Da tai xong: $LocalCf" -ForegroundColor Green
}

# 3. Khoi dong V-Mimic Studio FastAPI (neu cong 8000 chua chay)
$ServerProc = $null
$AlreadyRunning = $false
try {
    $resp = Invoke-WebRequest -Uri "$LocalUrl/health" -TimeoutSec 2 -UseBasicParsing
    if ($resp.StatusCode -eq 200) {
        $AlreadyRunning = $true
        Write-Host "[2/3] V-Mimic Studio dang chay san tai $LocalUrl" -ForegroundColor Green
    }
} catch {
    $AlreadyRunning = $false
}

if (-not $AlreadyRunning) {
    Write-Host "[2/3] Dang khoi dong V-Mimic Studio (MuJoCo 48-DOF + FastAPI) tai $LocalUrl ..." -ForegroundColor Yellow
    $ServerProc = Start-Process -FilePath $PyExe `
        -ArgumentList @("-m", "uvicorn", "src.studio_server:app", "--host", "127.0.0.1", "--port", "$Port") `
        -WorkingDirectory $Root `
        -PassThru `
        -WindowStyle Minimized

    $Ready = $false
    for ($i = 0; $i -lt 45; $i++) {
        Start-Sleep -Milliseconds 700
        if ($ServerProc.HasExited) {
            Write-Host "[LOI] May chu V-Mimic Studio dung dot ngot (ExitCode=$($ServerProc.ExitCode))." -ForegroundColor Red
            exit 1
        }
        try {
            $r = Invoke-WebRequest -Uri "$LocalUrl/health" -TimeoutSec 2 -UseBasicParsing
            if ($r.StatusCode -eq 200) {
                $Ready = $true
                break
            }
        } catch {}
    }
    if (-not $Ready) {
        Write-Host "[LOI] Het thoi gian cho /health tai $LocalUrl." -ForegroundColor Red
        if ($ServerProc -and -not $ServerProc.HasExited) { Stop-Process -Id $ServerProc.Id -Force }
        exit 1
    }
    Write-Host "      -> V-Mimic Studio da san sang tai $LocalUrl !" -ForegroundColor Green
}

# 4. Mo duong ham HTTPS cong khai qua Cloudflare Quick Tunnel
Write-Host "[3/3] Dang tao link HTTPS cong khai (trycloudflare.com)..." -ForegroundColor Yellow
Write-Host "      (Giu cua so nay mo trong luc demo; bam Ctrl+C de dung)" -ForegroundColor DarkGray
Write-Host ""

$UrlPrinted = $false
$ErrorActionPreference = "Continue"
try {
    & $CfExe tunnel --url $LocalUrl --no-autoupdate 2>&1 | ForEach-Object {
        $line = $_.ToString()
        if (-not $UrlPrinted -and $line -match "(https://[a-zA-Z0-9\-]+\.trycloudflare\.com)") {
            $PublicUrl = $Matches[1]
            $UrlPrinted = $true
            try { Set-Clipboard -Value $PublicUrl } catch {}
            Write-Host ""
            Write-Host "==================================================================" -ForegroundColor Green
            Write-Host "  DA SAN SANG! GUI LINK NAY CHO BGK / BAN BE / DIEN THOAI:" -ForegroundColor Green
            Write-Host ""
            Write-Host "    PUBLIC HTTPS :  $PublicUrl" -ForegroundColor Yellow
            Write-Host "    LOCAL PC     :  $LocalUrl" -ForegroundColor Cyan
            Write-Host ""
            Write-Host "  (Da tu dong COPY link Public HTTPS vao Clipboard — bam Ctrl+V!)" -ForegroundColor Green
            Write-Host "  Meo: Mo link tren dien thoai -> chon 'Trinh duyet (Cloud)' -> 'Cam Sau'" -ForegroundColor White
            Write-Host "       Bam Ctrl+C bat cu luc nao de dong duong ham an toan." -ForegroundColor DarkGray
            Write-Host "==================================================================" -ForegroundColor Green
            Write-Host ""
        }
    }
} finally {
    Write-Host ""
    Write-Host "Dang dong V-Mimic Studio & Cloudflare Tunnel..." -ForegroundColor Yellow
    if ($ServerProc -and -not $ServerProc.HasExited) {
        Stop-Process -Id $ServerProc.Id -Force -ErrorAction SilentlyContinue
    }
    Write-Host "Da dong an toan." -ForegroundColor Green
}
