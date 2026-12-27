$ErrorActionPreference = 'Stop'
$RootDir = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $RootDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    throw "Python venv not found at $VenvPython. Create it with Python 3.12 and install backend/requirements.txt."
}

Set-Location (Join-Path $RootDir "backend")
Write-Host "Starting CampusLens Backend (FastAPI + local llama.cpp) on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
& $VenvPython -m uvicorn app.main:app --host 127.0.0.1 --port 8000
