param(
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$cloudRoot = Join-Path $repoRoot "cloud_brain"
$healthUrl = "http://127.0.0.1:5000/api/health"
$dashboardUrl = "http://127.0.0.1:5000/"
$sessionResetUrl = "http://127.0.0.1:5000/api/session/reset"

function Test-EffMeetBackend {
    try {
        $response = Invoke-RestMethod -Uri $healthUrl -TimeoutSec 2
        return $response.status -eq "ok"
    }
    catch {
        return $false
    }
}

# Never reuse an idle backend from an earlier console launch: it retains old
# Python memory and old page code. Only stop a listener verified as EffMeet;
# an active recording is explicitly protected.
if (Test-EffMeetBackend) {
    $existing = Invoke-RestMethod -Uri $healthUrl -TimeoutSec 3
    if ($existing.experiment_state -eq "recording") {
        throw "An experiment is recording. Use End Experiment before opening a new console."
    }
    $listeners = @(Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction Stop)
    if ($listeners.Count -ne 1) {
        throw "Unable to identify one EffMeet backend listener on port 5000."
    }
    $oldBackendId = $listeners[0].OwningProcess
    $oldBackend = Get-CimInstance Win32_Process -Filter "ProcessId = $oldBackendId"
    if ($null -eq $oldBackend -or $oldBackend.Name -notmatch '^python.*\.exe$' -or $oldBackend.CommandLine -notmatch 'main_brain\.py') {
        throw "Port 5000 is not owned by the expected EffMeet Python backend. It was not stopped."
    }
    Stop-Process -Id $oldBackendId -ErrorAction Stop
    Start-Sleep -Milliseconds 500
}

if (-not (Test-EffMeetBackend)) {
    $venvPython = Join-Path $cloudRoot ".venv\Scripts\python.exe"
    if (Test-Path -LiteralPath $venvPython) {
        $python = $venvPython
    }
    else {
        $pythonCommand = Get-Command python -ErrorAction Stop
        $python = $pythonCommand.Source
    }

    $logRoot = Join-Path $cloudRoot "data\logs"
    New-Item -ItemType Directory -Path $logRoot -Force | Out-Null
    $timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
    $stdoutLog = Join-Path $logRoot "backend-$timestamp.log"
    $stderrLog = Join-Path $logRoot "backend-$timestamp-error.log"

    $backend = Start-Process `
        -FilePath $python `
        -ArgumentList @("main_brain.py") `
        -WorkingDirectory $cloudRoot `
        -WindowStyle Hidden `
        -RedirectStandardOutput $stdoutLog `
        -RedirectStandardError $stderrLog `
        -PassThru

    Write-Host "Starting EffMeet backend, process ID=$($backend.Id)..."
    $ready = $false
    for ($attempt = 0; $attempt -lt 60; $attempt++) {
        Start-Sleep -Seconds 1
        if (Test-EffMeetBackend) {
            $ready = $true
            break
        }
        if ($backend.HasExited) {
            break
        }
    }

    if (-not $ready) {
        Write-Host "Backend failed to start. Error log: $stderrLog" -ForegroundColor Red
        if (Test-Path -LiteralPath $stderrLog) {
            Get-Content -LiteralPath $stderrLog -Tail 30
        }
        if (-not $backend.HasExited) {
            Stop-Process -Id $backend.Id -Force -ErrorAction SilentlyContinue
        }
        throw "EffMeet backend startup failed."
    }
}

# The backend can stay alive after the browser is closed.  Explicitly begin a
# fresh session on every console launch so its dashboard never shows the last
# run's counters, messages, or microphone verification.
try {
    $reset = Invoke-RestMethod -Uri $sessionResetUrl -Method Post -TimeoutSec 8
    if ($reset.status -ne "success") {
        throw "Backend did not confirm a new session."
    }
    Write-Host "Previous console data cleared. A new experiment session is ready." -ForegroundColor Green
}
catch {
    throw "Could not create a fresh console session: $($_.Exception.Message). An experiment may still be recording; end it first."
}

if (-not $NoBrowser) {
    Write-Host "EffMeet backend is ready. Opening the experiment dashboard." -ForegroundColor Green
    Start-Process $dashboardUrl
}
else {
    Write-Host "EffMeet backend is ready. No recording has started." -ForegroundColor Green
}
