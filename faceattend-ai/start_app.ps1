# QuickAttend — Windows Launcher
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$PyExe = Join-Path $RootDir "backend\.venv\Scripts\python.exe"

if (-not (Test-Path $PyExe)) {
    Write-Host "Virtual environment not found. Running install.ps1 first..." -ForegroundColor Yellow
    & (Join-Path $RootDir "install.ps1")
}

Write-Host "Starting QuickAttend Backend (http://localhost:8000)..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$RootDir\backend'; & '$PyExe' -m uvicorn app.main:app --host 0.0.0.0 --port 8000"

Write-Host "Starting QuickAttend Frontend (http://localhost:5173)..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$RootDir\frontend'; npm run dev -- --host"

Start-Sleep -Seconds 3
Start-Process "http://localhost:5173"
Write-Host "QuickAttend is launching in your browser at http://localhost:5173" -ForegroundColor Green
