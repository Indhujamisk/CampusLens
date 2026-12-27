$ErrorActionPreference = 'Stop'
$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location (Join-Path $RootDir "frontend")
Write-Host "Starting CampusLens Frontend (Vite) on http://localhost:5173 ..." -ForegroundColor Cyan
npm run dev
