# Dot-source this first in every new terminal:   . .\scripts\env.ps1
# It keeps package caches, models and temp files on this drive instead of C:.
$root = Split-Path -Parent $PSScriptRoot
$local = Join-Path $root '.local'
foreach ($d in 'tmp', 'uv-cache', 'npm-cache', 'hf') {
    New-Item -ItemType Directory -Force (Join-Path $local $d) | Out-Null
}
$env:UV_CACHE_DIR = Join-Path $local 'uv-cache'
$env:npm_config_cache = Join-Path $local 'npm-cache'
$env:HF_HOME = Join-Path $local 'hf'
$env:TEMP = Join-Path $local 'tmp'
$env:TMP = $env:TEMP
