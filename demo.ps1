$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
    python -m venv .venv
    & .venv/Scripts/python -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Python dependencies failed' }
}
if (-not (Test-Path -LiteralPath 'frontend/dist/index.html')) {
    Push-Location frontend
    npm ci
    npm run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed' }
    Pop-Location
}
if (-not (Test-Path -LiteralPath 'contracts/artifacts/FedTrace.json')) {
    Push-Location contracts
    npm ci
    npm run compile
    if ($LASTEXITCODE -ne 0) { throw 'Contract compilation failed' }
    Pop-Location
}
& .venv/Scripts/python -m scripts.network
if ($LASTEXITCODE -ne 0) { throw 'Blockchain network failed. Is Docker Desktop running?' }
& .venv/Scripts/python -m fedtrace.cli demo
if ($LASTEXITCODE -ne 0) { throw 'Demonstration failed' }
& .venv/Scripts/python -m fedtrace.cli serve
