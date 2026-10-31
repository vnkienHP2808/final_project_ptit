param([switch]$Rebuild, [switch]$Background, [switch]$Live)
$ErrorActionPreference = 'Stop'
$serviceRoot = Split-Path -Parent $PSScriptRoot
$uiRoot = Join-Path $serviceRoot 'test_ui'
$pythonPath = Join-Path $serviceRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) { throw 'Missing AI_service/.venv. Use the existing project environment.' }
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) { throw 'Node.js and npm are required.' }
Push-Location -LiteralPath $uiRoot
try {
    if (-not (Test-Path -LiteralPath (Join-Path $uiRoot 'node_modules'))) {
        & npm.cmd ci --no-fund
        if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' }
    }
    if ($Rebuild -or -not (Test-Path -LiteralPath (Join-Path $uiRoot 'dist\index.html'))) {
        & npm.cmd run build
        if ($LASTEXITCODE -ne 0) { throw 'UI build failed.' }
    }
} finally { Pop-Location }
# Only an explicit -Live invocation enables billed calls; inherited flags never opt in.
$env:AI_TEST_UI_ALLOW_LIVE = if ($Live) { '1' } else { '0' }
if ($Live) {
    Write-Host 'Open http://127.0.0.1:8010 and select API that (live). Sending questions incurs provider charges.'
} else {
    Write-Host 'Open http://127.0.0.1:8010 - mock/replay only.'
}
if ($Background) {
    $runRoot = Join-Path $uiRoot '.run'
    New-Item -ItemType Directory -Path $runRoot -Force | Out-Null
    $server = Start-Process -FilePath $pythonPath -ArgumentList @('-m', 'uvicorn', 'devtools.ui_gateway:app', '--host', '127.0.0.1', '--port', '8010') -WorkingDirectory $serviceRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $runRoot 'gateway.stdout.log') -RedirectStandardError (Join-Path $runRoot 'gateway.stderr.log')
    $server.Id | Set-Content -LiteralPath (Join-Path $runRoot 'gateway.pid')
    Write-Host "Background process: $($server.Id). Logs: test_ui/.run/"
    return
}
Write-Host 'Ctrl+C to stop.'
Push-Location -LiteralPath $serviceRoot
try {
    & $pythonPath -m uvicorn devtools.ui_gateway:app --host 127.0.0.1 --port 8010
} finally { Pop-Location }
