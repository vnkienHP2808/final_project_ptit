param([switch]$Foreground)
$ErrorActionPreference = 'Stop'
$chatRoot = Split-Path -Parent $PSScriptRoot
$chatCompose = Join-Path (Split-Path -Parent $chatRoot) 'docker-compose.yml'
$chatPython = Join-Path $chatRoot '.venv\Scripts\python.exe'
$chatRun = Join-Path $chatRoot 'test_ui\.run'
$chatTunnelKey = Join-Path $env:USERPROFILE '.ssh\chatbot_ec2_tunnel_20261025'
if (-not (Test-Path -LiteralPath $chatTunnelKey)) { throw 'Missing restricted EC2 tunnel key.' }
New-Item -ItemType Directory -Path $chatRun -Force | Out-Null

# Use the shared platform stack. Only this explicit bridge command publishes the AI API locally.
Push-Location $chatRoot
try {
    $chatHealth = $null
    try { $chatHealth = Invoke-RestMethod 'http://127.0.0.1:8000/health' -TimeoutSec 3 } catch {}
    if ($chatHealth.status -ne 'ok') {
        if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) {
            throw 'Port 8000 belongs to another service; no process was stopped.'
        }
        & docker compose -f $chatCompose run --detach --build --publish '127.0.0.1:8000:8000' ai-service
        if ($LASTEXITCODE -ne 0) { throw 'Check Docker Desktop and the repository root .env, then run this script again.' }
        $chatReadyDeadline = (Get-Date).AddMinutes(15)
        do {
            try { $chatHealth = Invoke-RestMethod 'http://127.0.0.1:8000/health' -TimeoutSec 3 } catch {}
            if ($chatHealth.status -eq 'ok') { break }
            Start-Sleep -Seconds 2
        } while ((Get-Date) -lt $chatReadyDeadline)
        if ($chatHealth.status -ne 'ok') { throw 'The containerized AI API did not become healthy within 15 minutes; inspect its Docker logs.' }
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
