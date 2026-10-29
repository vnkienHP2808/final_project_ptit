param([switch]$Legacy)
$ErrorActionPreference = 'Stop'
$taskServiceRoot = Split-Path -Parent $PSScriptRoot
$taskListeners = @(Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue)
foreach ($taskListener in $taskListeners) {
    $taskProcess = Get-CimInstance Win32_Process -Filter "ProcessId = $($taskListener.OwningProcess)"
    if ($taskProcess.CommandLine -notmatch 'uvicorn app\.main:app') {
        throw 'Port 8000 is owned by a different application; backend restart cancelled.'
    }
    Stop-Process -Id $taskListener.OwningProcess
}
$env:HF_HUB_OFFLINE = '1'
$env:TAX_QA_STATEMENT_GROUNDING_ENABLED = if ($Legacy) { 'false' } else { 'true' }
if ($Legacy) { $env:TAX_QA_CONVERSATION_MEMORY_ENABLED = 'false' }
if ($Legacy) { $env:TAX_QA_REQUEST_UNITS_ENABLED = 'false' }
$taskRun = Join-Path $taskServiceRoot '.run'
New-Item -ItemType Directory -Path $taskRun -Force | Out-Null
$taskBackend = Start-Process -FilePath (Join-Path $taskServiceRoot '.venv\Scripts\python.exe') `
    -ArgumentList '-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000' `
    -WorkingDirectory $taskServiceRoot -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $taskRun 'backend-statement-v15.stdout.log') `
    -RedirectStandardError (Join-Path $taskRun 'backend-statement-v15.stderr.log')
Write-Output "Backend launcher PID: $($taskBackend.Id); statement grounding: $(-not $Legacy)"
