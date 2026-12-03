$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot

Write-Host "Starting NeerNeeti backend (port 8001)..." -ForegroundColor Green
$backendProc = Start-Process -FilePath "$Root\backend\.venv\Scripts\uvicorn.exe" `
    -ArgumentList "app.main:app", "--port", "8001" `
    -WorkingDirectory "$Root\backend" `
    -PassThru

Write-Host "Starting NeerNeeti frontend (port 5173)..." -ForegroundColor Green
$frontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory "$Root\frontend" `
    -PassThru

Start-Sleep -Seconds 3

try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:8001/api/health" -TimeoutSec 5
    Write-Host "Backend health: $($health.status)" -ForegroundColor Cyan
    Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8001/api/reset" -TimeoutSec 5 | Out-Null
    Write-Host "Demo village reset to seeded state." -ForegroundColor Cyan
    $weather = Invoke-RestMethod -Uri "http://127.0.0.1:8001/api/weather" -TimeoutSec 5
    Write-Host "Weather ready (source: $($weather.source), ET0: $($weather.et0_today_mm) mm)." -ForegroundColor Cyan
} catch {
    Write-Warning "Backend check failed: $_"
}

Write-Host "`nNeerNeeti is running at http://localhost:5173/" -ForegroundColor Yellow
Write-Host "Press Enter to stop both servers..."
Read-Host | Out-Null

Stop-Process -Id $backendProc.Id -ErrorAction SilentlyContinue
Stop-Process -Id $frontendProc.Id -ErrorAction SilentlyContinue
