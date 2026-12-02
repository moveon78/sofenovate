[CmdletBinding()]
param(
    [switch]$Install,
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$runtimeDir = Join-Path $projectRoot '.runtime'
$pidFile = Join-Path $runtimeDir 'dev-server.pid'
$backendEnv = Join-Path $projectRoot 'backend\.env'
$backendEnvExample = Join-Path $projectRoot 'backend\.env.example'

function Require-Command([string]$Name) {
    $command = Get-Command $Name -ErrorAction SilentlyContinue
    if (-not $command) {
        throw "Command not found: $Name. Install Python 3.10+ and Node.js 18+ first."
    }
    return $command.Source
}

function Test-PortOpen([int]$Port) {
    return $null -ne (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

function Invoke-Checked([string]$Executable, [string[]]$Arguments) {
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed: $Executable $($Arguments -join ' ')"
    }
}

$python = Require-Command 'python'
$npm = Require-Command 'npm.cmd'

Set-Location $projectRoot

$backendRunning = Test-PortOpen 8000
$frontendRunning = Test-PortOpen 5173
if ($backendRunning -and $frontendRunning) {
    Write-Host 'The project is already running: http://127.0.0.1:5173' -ForegroundColor Green
    if (-not $NoBrowser) { Start-Process 'http://127.0.0.1:5173' }
    exit 0
}
if ($backendRunning -or $frontendRunning) {
    throw 'Port 8000 or 5173 is already in use. Check the existing service or run .\stop.ps1 first.'
}

if (-not (Test-Path -LiteralPath $backendEnv)) {
    Copy-Item -LiteralPath $backendEnvExample -Destination $backendEnv
    Write-Host 'Created backend/.env. Basic local question-bank features work without AI keys.' -ForegroundColor Yellow
}

if ($Install -or -not (Test-Path -LiteralPath (Join-Path $projectRoot 'node_modules\concurrently'))) {
    Write-Host 'Installing root dependencies...' -ForegroundColor Cyan
    Invoke-Checked $npm @('install')
}
if ($Install -or -not (Test-Path -LiteralPath (Join-Path $projectRoot 'frontend\node_modules'))) {
    Write-Host 'Installing frontend dependencies...' -ForegroundColor Cyan
    Invoke-Checked $npm @('--prefix', (Join-Path $projectRoot 'frontend'), 'install')
}

& $python -c 'import fastapi, sqlalchemy, uvicorn, dotenv'
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Installing backend dependencies...' -ForegroundColor Cyan
    Invoke-Checked $python @('-m', 'pip', 'install', '-r', (Join-Path $projectRoot 'backend\requirements.txt'))
}

New-Item -ItemType Directory -Force -Path $runtimeDir | Out-Null
$process = Start-Process -FilePath $npm -ArgumentList @('run', 'dev') -WorkingDirectory $projectRoot -PassThru -WindowStyle Normal
Set-Content -LiteralPath $pidFile -Value $process.Id -Encoding ascii

for ($attempt = 0; $attempt -lt 30; $attempt++) {
    Start-Sleep -Seconds 1
    if ((Test-PortOpen 8000) -and (Test-PortOpen 5173)) { break }
}

if ((Test-PortOpen 8000) -and (Test-PortOpen 5173)) {
    Write-Host 'Ready: frontend http://127.0.0.1:5173, API docs http://127.0.0.1:8000/docs' -ForegroundColor Green
    if (-not $NoBrowser) { Start-Process 'http://127.0.0.1:5173' }
} else {
    Write-Host 'Services were not ready within 30 seconds. Check the startup window for errors.' -ForegroundColor Yellow
}
