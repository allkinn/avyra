$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "Python 3.11+ is required."
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw "Node.js 20+ and npm are required."
}

if (-not (Test-Path ".venv")) {
    py -3 -m venv .venv
}
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
$VenvAlembic = Join-Path $Root ".venv\Scripts\alembic.exe"

& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -e ".[dev]"
& $VenvAlembic -c backend/alembic.ini upgrade head
npm --prefix frontend install

$BackendCommand = "& '$VenvPython' -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000"
$FrontendCommand = "Set-Location '$Root\frontend'; npm run dev -- --host 127.0.0.1"
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $BackendCommand
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $FrontendCommand

Write-Host ""
Write-Host "Avyra local workspace started in two PowerShell windows:"
Write-Host "  Frontend: http://127.0.0.1:5173"
Write-Host "  API:      http://127.0.0.1:8000"
Write-Host "  API docs: http://127.0.0.1:8000/docs"
