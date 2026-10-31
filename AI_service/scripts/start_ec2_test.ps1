param([switch]$Foreground)
$ErrorActionPreference = 'Stop'
$chatRoot = Split-Path -Parent $PSScriptRoot
$chatPython = Join-Path $chatRoot '.venv\Scripts\python.exe'
$chatRun = Join-Path $chatRoot 'test_ui\.run'
$chatTunnelKey = Join-Path $env:USERPROFILE '.ssh\chatbot_ec2_tunnel_20261025'
if (-not (Test-Path -LiteralPath $chatTunnelKey)) { throw 'Missing restricted EC2 tunnel key.' }
New-Item -ItemType Directory -Path $chatRun -Force | Out-Null

# Start only the AI development database/cache, without ingestion or background workers.
Push-Location $chatRoot
try {
    & docker compose -f docker-compose.dev.yml up -d postgres redis
    if ($LASTEXITCODE -ne 0) { throw 'Start Docker Desktop, then run this script again.' }
    $chatHealth = $null
    try { $chatHealth = Invoke-RestMethod 'http://127.0.0.1:8000/health' -TimeoutSec 3 } catch {}
    if ($chatHealth.status -ne 'ok') {
        if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) {
            throw 'Port 8000 belongs to another service; no process was stopped.'
        }
        $chatBackend = Start-Process -FilePath $chatPython -ArgumentList '-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000' -WorkingDirectory $chatRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $chatRun 'backend-ec2.stdout.log') -RedirectStandardError (Join-Path $chatRun 'backend-ec2.stderr.log') -PassThru
        $chatBackend.Id | Set-Content -LiteralPath (Join-Path $chatRun 'backend-ec2.pid')
    }
    $chatPidFile = Join-Path $chatRun 'ec2-tunnel.pid'
    if (Test-Path -LiteralPath $chatPidFile) {
        $chatExistingId = [int](Get-Content -LiteralPath $chatPidFile -Raw)
        $chatExisting = Get-CimInstance Win32_Process -Filter "ProcessId=$chatExistingId" -ErrorAction SilentlyContinue
        if ($chatExisting -and $chatExisting.CommandLine -like '*run_ec2_tunnel.py*') {
            Write-Output 'EC2 bridge is already running.'
            return
        }
    }
    if ($Foreground) {
        & $chatPython -u scripts/run_ec2_tunnel.py
    } else {
        $chatSupervisor = Start-Process -FilePath $chatPython -ArgumentList '-u','scripts/run_ec2_tunnel.py' -WorkingDirectory $chatRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $chatRun 'ec2-tunnel.stdout.log') -RedirectStandardError (Join-Path $chatRun 'ec2-tunnel.stderr.log') -PassThru
        $chatSupervisor.Id | Set-Content -LiteralPath $chatPidFile
        Write-Output "EC2 bridge supervisor PID: $($chatSupervisor.Id)"
    }
} finally { Pop-Location }
