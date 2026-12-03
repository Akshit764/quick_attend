# Optional Windows Defender Firewall Rule Setup (Run as Administrator if accessing from LAN)
# Keeps Public networks blocked while allowing Private LAN access to QuickAttend ports 8000 & 5173.

$ErrorActionPreference = "Stop"
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host "Please run this script in an Administrator PowerShell window to configure Windows Firewall rules." -ForegroundColor Yellow
    exit 1
}

New-NetFirewallRule -DisplayName "QuickAttend Backend (8000)" -Direction Inbound -LocalPort 8000 -Protocol TCP -Action Allow -Profile Private -ErrorAction SilentlyContinue
New-NetFirewallRule -DisplayName "QuickAttend Frontend (5173)" -Direction Inbound -LocalPort 5173 -Protocol TCP -Action Allow -Profile Private -ErrorAction SilentlyContinue
Write-Host "Windows Firewall rules configured for Private network access (ports 8000 & 5173)." -ForegroundColor Green
