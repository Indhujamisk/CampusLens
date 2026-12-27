$ErrorActionPreference = 'Stop'
$RootDir = Split-Path -Parent $PSScriptRoot
$Dest = Join-Path $RootDir "models\bge-small-en-v1.5"
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $Dest "1_Pooling") | Out-Null

$ModelFile = Join-Path $Dest "model.safetensors"
if (Test-Path $ModelFile) {
    Write-Host "Embedding model already exists at $Dest" -ForegroundColor Green
    exit 0
}

$Base = "https://huggingface.co/BAAI/bge-small-en-v1.5/resolve/main"
$Files = @(
    "config.json",
    "config_sentence_transformers.json",
    "modules.json",
    "sentence_bert_config.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "vocab.txt",
    "1_Pooling/config.json",
    "model.safetensors"
)
Write-Host "Downloading BAAI/bge-small-en-v1.5 (~128 MB) locally..." -ForegroundColor Cyan
foreach ($f in $Files) {
    $out = Join-Path $Dest ($f -replace '/', '\')
    curl.exe -L --retry 3 -sS -o $out "$Base/$f"
}
Write-Host "Done! Saved BAAI/bge-small-en-v1.5 to $Dest" -ForegroundColor Green
