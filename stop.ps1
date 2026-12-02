$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$pidFile = Join-Path $projectRoot '.runtime\dev-server.pid'

if (-not (Test-Path -LiteralPath $pidFile)) {
    Write-Host 'No startup record was found. Nothing to stop.' -ForegroundColor Yellow
    exit 0
}

$rootPid = [int](Get-Content -LiteralPath $pidFile -Raw)
function Stop-ProcessTree([int]$ProcessId) {
    $children = Get-CimInstance Win32_Process -Filter "ParentProcessId = $ProcessId" -ErrorAction SilentlyContinue
    foreach ($child in $children) { Stop-ProcessTree $child.ProcessId }
    Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
}

Stop-ProcessTree $rootPid
Remove-Item -LiteralPath $pidFile -Force
Write-Host 'Stopped the frontend and backend processes started by this script.' -ForegroundColor Green
