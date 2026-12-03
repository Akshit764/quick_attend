# QuickAttend — Automated Windows Installer
$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RootDir

Write-Host "====================================================" -ForegroundColor Cyan
Write-Host "   QuickAttend — Automated Installation Wizard     " -ForegroundColor Cyan
Write-Host "====================================================" -ForegroundColor Cyan

# 1. Verify Python & Node.js
Write-Host "`n[1/6] Checking Python and Node.js prerequisites..." -ForegroundColor Yellow
$pyVer = & python --version 2>&1
if ($LASTEXITCODE -ne 0) { throw "Python 3.12+ is required. Install from https://www.python.org/" }
$nodeVer = & node --version 2>&1
if ($LASTEXITCODE -ne 0) { throw "Node.js 20+ is required. Install from https://nodejs.org/" }
Write-Host "  Found $pyVer and Node $nodeVer" -ForegroundColor Green

# 2. Generate secure .env if not present
Write-Host "`n[2/6] Configuring environment & cryptographic keys..." -ForegroundColor Yellow
$envPath = Join-Path $RootDir ".env"
$envExample = Join-Path $RootDir ".env.example"
if (-not (Test-Path $envPath)) {
    Copy-Item $envExample $envPath
    $keysJson = & python -c "import secrets, json; from cryptography.fernet import Fernet; print(json.dumps({'sk': secrets.token_hex(32), 'jwt': secrets.token_hex(32), 'fernet': Fernet.generate_key().decode()}))"
    $keys = $keysJson | ConvertFrom-Json
    $content = Get-Content $envPath -Raw
    $content = $content -replace "SECRET_KEY=.*", "SECRET_KEY=$($keys.sk)"
    $content = $content -replace "JWT_SECRET_KEY=.*", "JWT_SECRET_KEY=$($keys.jwt)"
    $content = $content -replace "BIOMETRIC_ENCRYPTION_KEY=", "BIOMETRIC_ENCRYPTION_KEY=$($keys.fernet)"
    # Use SQLite locally unless user configures PostgreSQL
    $sqliteUrl = "sqlite:///$($RootDir.Replace('\','/'))/database/faceattend.db"
    $content = $content -replace "DATABASE_URL=.*", "DATABASE_URL=$sqliteUrl"
    Set-Content -Path $envPath -Value $content -Encoding UTF8
    Write-Host "  Generated .env with unique AES/Fernet biometric & JWT keys." -ForegroundColor Green
} else {
    Write-Host "  Existing .env preserved." -ForegroundColor Green
}

# 3. Backend virtualenv & dependencies
Write-Host "`n[3/6] Setting up Python backend virtual environment..." -ForegroundColor Yellow
$venvDir = Join-Path $RootDir "backend\.venv"
if (-not (Test-Path $venvDir)) {
    & python -m venv --system-site-packages $venvDir
}
$pipExe = Join-Path $venvDir "Scripts\pip.exe"
$pyExe = Join-Path $venvDir "Scripts\python.exe"
$alembicExe = Join-Path $venvDir "Scripts\alembic.exe"

& $pipExe install -r (Join-Path $RootDir "backend\requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Backend pip install failed." }

# 4. Run database migrations
Write-Host "`n[4/6] Applying Alembic database migrations..." -ForegroundColor Yellow
Push-Location (Join-Path $RootDir "backend")
& $alembicExe upgrade head
Pop-Location

# 5. Frontend dependencies & production build
Write-Host "`n[5/6] Installing frontend packages & building bundle..." -ForegroundColor Yellow
Push-Location (Join-Path $RootDir "frontend")
& npm install
if ($LASTEXITCODE -ne 0) { Pop-Location; throw "npm install failed." }
& npm run build
if ($LASTEXITCODE -ne 0) { Pop-Location; throw "Frontend build failed." }
Pop-Location

# 6. Verify system & firewall integrity
Write-Host "`n[6/6] Running system & file firewall integrity checks..." -ForegroundColor Yellow
& $pyExe (Join-Path $RootDir "scripts\verify_system.py")
if ($LASTEXITCODE -ne 0) { throw "System integrity check failed." }

Write-Host "`nInstallation Complete! Run .\start_app.bat or .\start_app.ps1 to launch QuickAttend." -ForegroundColor Green
