# Starts the database, the API and the user interface in one window, and opens the browser.
# "Start TalentMatch.bat" runs this. It needs the one-time installation from README.md.
$ErrorActionPreference = 'Stop'
$site = 'http://localhost:5173'
$api = 'http://127.0.0.1:8000/api/v1/health'

Set-Location (Split-Path -Parent $PSScriptRoot)
. .\scripts\env.ps1
$logs = Join-Path (Get-Location) '.local\logs'
New-Item -ItemType Directory -Force $logs | Out-Null
# An empty file as input for the programs, so that they leave the keyboard to this window.
$nothing = Join-Path $logs 'no-input.txt'
if (-not (Test-Path $nothing)) { New-Item -ItemType File $nothing | Out-Null }

function Test-Site([string]$Address) {
    try { (Invoke-WebRequest $Address -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200 } catch { $false }
}

function Test-Port([int]$Port) {
    [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

# Runs a program in this window, so that closing the window also stops it.
function Start-Part([string]$Name, [string]$Program, [string[]]$Arguments) {
    $process = Start-Process $Program $Arguments -NoNewWindow -PassThru -RedirectStandardInput $nothing `
        -RedirectStandardOutput "$logs\$Name.log" -RedirectStandardError "$logs\$Name-errors.log"
    $null = $process.Handle   # without this, the exit code is not available later
    $process
}

function Wait-Part([string]$Name, $Process, [string]$Address) {
    $limit = (Get-Date).AddSeconds(90)
    while (-not (Test-Site $Address)) {
        if ($Process.HasExited -or (Get-Date) -gt $limit) {
            throw "The $Name did not start. The reason is in $logs\$Name-errors.log"
        }
        Start-Sleep -Milliseconds 500
    }
}

$parts = @()
$startedDatabase = $false
try {
    Write-Host "`n  TalentMatch`n" -ForegroundColor Cyan

    if ((Test-Site $api) -and (Test-Site $site)) {
        Write-Host '  It is already running. Opening the browser.'
        Start-Process $site
        Start-Sleep 3
        exit 0
    }
    $needed = [ordered]@{
        '.env'                                 = 'the settings file'
        '.venv\Scripts\python.exe'             = 'the Python packages'
        'frontend\node_modules\vite\bin\vite.js' = 'the user interface packages'
        '.local\pgsql\bin\pg_ctl.exe'          = 'the database program'
    }
    foreach ($file in $needed.Keys) {
        if (-not (Test-Path $file)) {
            throw "$($needed[$file]) is missing ($file). Follow 'Installation' in README.md once."
        }
    }
    foreach ($port in 8000, 5173) {
        if (Test-Port $port) {
            throw "Another program uses port $port. Close other TalentMatch windows and try again."
        }
    }

    Write-Host '  1 of 3  Database'
    $startedDatabase = -not (Test-Port 5433)
    & .\scripts\db.ps1 start | Out-Null
    # Alembic reports its progress as errors, which would stop this script.
    $ErrorActionPreference = 'Continue'
    & .venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head 2>"$logs\tables.log"
    $ErrorActionPreference = 'Stop'
    if ($LASTEXITCODE -ne 0) { throw "The database tables could not be updated. See $logs\tables.log" }

    Write-Host '  2 of 3  API'
    $parts += Start-Part 'api' '.venv\Scripts\python.exe' @('-m', 'uvicorn', 'app.main:app')
    Wait-Part 'api' $parts[-1] $api

    Write-Host '  3 of 3  User interface'
    $env:CI = 'true'   # stops Vite from listening to the keyboard
    $vite = 'node_modules\vite\bin\vite.js'
    Push-Location frontend
    try { $parts += Start-Part 'interface' 'node.exe' @($vite, '--port', '5173', '--strictPort') }
    finally { Pop-Location }
    Wait-Part 'interface' $parts[-1] $site

    Start-Process $site
    Write-Host "`n  Ready: $site" -ForegroundColor Green
    Write-Host "  Keep this window open while you use TalentMatch. Press Q to stop it.`n"

    while ($true) {
        if ([Console]::KeyAvailable -and [Console]::ReadKey($true).Key -eq 'Q') { break }
        if ($parts | Where-Object HasExited) { throw "A part of TalentMatch stopped. See $logs" }
        Start-Sleep -Milliseconds 300
    }
} catch {
    Write-Host "`n  $($_.Exception.Message)" -ForegroundColor Red
    $failed = $true
} finally {
    if ($parts) { Write-Host '  Stopping ...' }
    foreach ($part in $parts) {
        if (-not $part.HasExited) { & taskkill.exe /PID $part.Id /T /F | Out-Null }
    }
    if ($startedDatabase) { & .\scripts\db.ps1 stop | Out-Null }
}
if ($failed) { exit 1 }
