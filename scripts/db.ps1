# Runs the project's own PostgreSQL from .local\pgsql. No Windows service, no admin rights.
# Usage: .\scripts\db.ps1 start | stop | status
param([Parameter(Mandatory)][ValidateSet('start', 'stop', 'status')][string]$Action)
$ErrorActionPreference = 'Stop'

$local = Join-Path (Split-Path -Parent $PSScriptRoot) '.local'
$bin = Join-Path $local 'pgsql\bin'
$data = Join-Path $local 'pgdata'
$passwordFile = Join-Path $local 'pg-superuser.txt'
$port = 5433   # not 5432, so it cannot clash with another PostgreSQL

if (-not (Test-Path "$bin\pg_ctl.exe")) {
    throw "PostgreSQL not found in $bin. See 'Installation' in README.md."
}

function Invoke-Pg([string]$Exe, [string[]]$Arguments) {
    $out = & "$bin\$Exe.exe" @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Exe failed with exit code $LASTEXITCODE" }
    $out
}

function Test-Running {
    & "$bin\pg_isready.exe" -q -h 127.0.0.1 -p $port
    $LASTEXITCODE -eq 0
}

if ($Action -eq 'status') {
    if (Test-Running) { "PostgreSQL is running on 127.0.0.1:$port" } else { 'PostgreSQL is stopped' }
    return
}

if ($Action -eq 'stop') {
    if (Test-Running) { Invoke-Pg 'pg_ctl' @('stop', '-D', $data, '-m', 'fast') } else { 'Already stopped' }
    return
}

if (-not (Test-Path "$data\PG_VERSION")) {
    'First run: creating the database cluster...'
    [IO.File]::WriteAllText($passwordFile, [guid]::NewGuid().ToString('N'))
    Invoke-Pg 'initdb' @('-D', $data, '-U', 'postgres', '-A', 'scram-sha-256',
        "--pwfile=$passwordFile", '-E', 'UTF8', '--locale=C') | Out-Null
}

if (-not (Test-Running)) {
    # Start-Process detaches the server so it does not hold this terminal open.
    $arguments = "start -D `"$data`" -l `"$local\postgres.log`" -w -t 60 -o `"-p $port -h 127.0.0.1`""
    $process = Start-Process "$bin\pg_ctl.exe" $arguments -WindowStyle Hidden -PassThru
    $process.WaitForExit()
    if (-not (Test-Running)) { throw "PostgreSQL did not start. See $local\postgres.log" }
}

# The app logs in as an ordinary role, not as the superuser.
$env:PGPASSWORD = [IO.File]::ReadAllText($passwordFile)
try {
    $admin = @('-h', '127.0.0.1', '-p', "$port", '-U', 'postgres', '-d', 'postgres', '-v', 'ON_ERROR_STOP=1', '-qtAc')
    if (-not (Invoke-Pg 'psql' ($admin + "SELECT 1 FROM pg_roles WHERE rolname = 'talentmatch'"))) {
        Invoke-Pg 'psql' ($admin + "CREATE ROLE talentmatch LOGIN PASSWORD 'talentmatch'")
    }
    foreach ($name in 'talentmatch', 'talentmatch_test') {
        if (-not (Invoke-Pg 'psql' ($admin + "SELECT 1 FROM pg_database WHERE datname = '$name'"))) {
            Invoke-Pg 'psql' ($admin + "CREATE DATABASE $name OWNER talentmatch")
        }
    }
} finally {
    Remove-Item Env:PGPASSWORD
}
"PostgreSQL is running on 127.0.0.1:$port"
