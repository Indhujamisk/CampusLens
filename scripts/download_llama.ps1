$ErrorActionPreference = 'Stop'
$RootDir = Split-Path -Parent $PSScriptRoot
$BinDir = Join-Path $RootDir "bin\llama"
New-Item -ItemType Directory -Force -Path $BinDir | Out-Null

$ServerExe = Join-Path $BinDir "llama-server.exe"
if (Test-Path $ServerExe) {
    Write-Host "llama-server.exe already present at $ServerExe" -ForegroundColor Green
    exit 0
}

$LlamaUrl = "https://github.com/ggml-org/llama.cpp/releases/download/b13733/llama-b13733-bin-win-cpu-x64.zip"
$ZipPath = Join-Path $RootDir "bin\llama.zip"

Write-Host "Downloading llama.cpp CPU x64 binary (~27 MB)..." -ForegroundColor Cyan
Invoke-WebRequest -Uri $LlamaUrl -OutFile $ZipPath -UseBasicParsing
Expand-Archive -Path $ZipPath -DestinationPath $BinDir -Force
Remove-Item $ZipPath -Force

if (-not (Test-Path $ServerExe)) {
    throw "llama-server.exe not found after extraction. Check https://github.com/ggml-org/llama.cpp/releases"
}

Write-Host "Done! Installed $ServerExe" -ForegroundColor Green
