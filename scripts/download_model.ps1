$ErrorActionPreference = 'Stop'
$RootDir = Split-Path -Parent $PSScriptRoot
$ModelsDir = Join-Path $RootDir "models"
New-Item -ItemType Directory -Force -Path $ModelsDir | Out-Null

$ModelFile = "Qwen3-1.7B-Q4_K_M.gguf"
$ModelPath = Join-Path $ModelsDir $ModelFile
$ModelUrl = "https://huggingface.co/unsloth/Qwen3-1.7B-GGUF/resolve/main/$ModelFile"

if (Test-Path $ModelPath) {
    $mb = [math]::Round((Get-Item $ModelPath).Length / 1MB, 1)
    Write-Host "Model already exists: $ModelPath ($mb MB)" -ForegroundColor Green
    exit 0
}

Write-Host "Downloading Qwen3-1.7B Q4_K_M GGUF (~1.05 GB) from Hugging Face..." -ForegroundColor Cyan
Write-Host "Source: $ModelUrl"
Write-Host "Base model: Qwen/Qwen3-1.7B (Apache 2.0)"
curl.exe -L --retry 3 -o $ModelPath $ModelUrl

if (-not (Test-Path $ModelPath)) {
    throw "Download failed. Check your internet connection or download manually into $ModelPath"
}

$mb = [math]::Round((Get-Item $ModelPath).Length / 1MB, 1)
Write-Host "Done! Saved to $ModelPath ($mb MB)" -ForegroundColor Green
