$ErrorActionPreference = 'Stop'
$RootDir = Split-Path -Parent $PSScriptRoot
Write-Host "Launching CampusLens (Backend + Frontend)..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", "`"$RootDir\scripts\start_backend.ps1`""
Start-Sleep -Seconds 3
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", "`"$RootDir\scripts\start_frontend.ps1`""
Write-Host "CampusLens starting. Open http://localhost:5173 in your browser." -ForegroundColor Green
