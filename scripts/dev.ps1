$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Create .venv and install backend/requirements-dev.txt first.' }
$logDir = Join-Path $root 'data/dev-logs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$backend = $null
$frontend = $null
try {
    $backend = Start-Process -FilePath $python -ArgumentList 'backend/start.py --mode development --port 18680' -WorkingDirectory $root -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir 'backend.out.log') -RedirectStandardError (Join-Path $logDir 'backend.err.log')
    $frontend = Start-Process -FilePath 'cmd.exe' -ArgumentList '/d /c npm run dev -- --port 5173 --strictPort' -WorkingDirectory (Join-Path $root 'frontend') -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir 'frontend.out.log') -RedirectStandardError (Join-Path $logDir 'frontend.err.log')
    Write-Host 'Open http://127.0.0.1:5173. Press Ctrl+C to stop. Logs: data/dev-logs'
    while (-not $backend.HasExited -and -not $frontend.HasExited) { Start-Sleep -Seconds 1 }
    throw 'A development process stopped. Check data/dev-logs.'
} finally {
    foreach ($process in @($backend, $frontend)) {
        if ($null -ne $process -and -not $process.HasExited) { & taskkill.exe /PID $process.Id /T /F | Out-Null }
    }
}
