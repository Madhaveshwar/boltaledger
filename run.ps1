<#
  BoltaLedger - Windows launcher (no bash needed).
  Builds the frontend, installs backend dependencies in a local virtualenv, and serves app + API on http://localhost:8000
  Usage (PowerShell):   .\run.ps1            # or double-click run.bat
                        .\run.ps1 -Port 9000
                        .\run.ps1 -SkipBuild  # reuse the existing frontend\dist
#>
param([int]$Port = 8000, [switch]$SkipBuild)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

function Find-Python {
  $cands = @( @{ Exe = 'py'; Args = @('-3') }, @{ Exe = 'python'; Args = @() }, @{ Exe = 'python3'; Args = @() } )
  foreach ($c in $cands) {
    if (Get-Command $c.Exe -ErrorAction SilentlyContinue) {
      try {
        $v = (& $c.Exe @($c.Args) --version 2>&1) | Out-String
        if ($v -match 'Python 3\.(\d+)' -and [int]$Matches[1] -ge 10) { return $c }
      } catch { }
    }
  }
  throw 'Python 3.10+ not found. Install it from https://www.python.org/downloads/ (tick "Add python.exe to PATH"), then re-run.'
}

# ---- frontend ----
if (-not $SkipBuild) {
  if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw 'Node.js not found. Install the LTS version from https://nodejs.org/ then re-run (or use -SkipBuild if frontend\dist already exists).' }
  Push-Location (Join-Path $Root 'frontend')
  try {
    if (-not (Test-Path 'node_modules')) { Write-Host '> npm install' -ForegroundColor Cyan; npm install; if ($LASTEXITCODE -ne 0) { throw 'npm install failed' } }
    Write-Host '> npm run build' -ForegroundColor Cyan; npm run build; if ($LASTEXITCODE -ne 0) { throw 'frontend build failed' }
  } finally { Pop-Location }
} elseif (-not (Test-Path (Join-Path $Root 'frontend\dist\index.html'))) { throw 'frontend\dist is missing; run without -SkipBuild first.' }

# ---- backend ----
$py = Find-Python
$Backend = Join-Path $Root 'backend'
$Venv = Join-Path $Root '.venv'
$VenvPy = Join-Path $Venv 'Scripts\python.exe'
if (-not (Test-Path $VenvPy)) { Write-Host '> creating virtualenv .venv' -ForegroundColor Cyan; & $py.Exe @($py.Args) -m venv $Venv; if ($LASTEXITCODE -ne 0) { throw 'could not create virtualenv' } }
Write-Host '> installing backend requirements' -ForegroundColor Cyan
$Req = Join-Path $Backend 'requirements.txt'
& $VenvPy -m pip install -q -r $Req
if ($LASTEXITCODE -ne 0) {
  Write-Host 'Optional speech packages (edge-tts / gTTS) could not be installed; continuing without server Telugu/Hindi speech.' -ForegroundColor Yellow
  $Core = Join-Path $env:TEMP 'bolta-req-core.txt'
  Get-Content $Req | Where-Object { $_ -notmatch '^(?i)(edge-tts|gtts)' } | Set-Content $Core
  & $VenvPy -m pip install -q -r $Core; if ($LASTEXITCODE -ne 0) { throw 'pip install failed' }
}

if (-not (Test-Path (Join-Path $Backend '.env'))) { Write-Host 'Note: no backend\.env found (optional). Copy .env.example to backend\.env to set API keys / BOLTA_JWT_SECRET.' -ForegroundColor Yellow }
Write-Host "`nBoltaLedger running at http://localhost:$Port   (Ctrl+C to stop)`nDemo login: demo@boltaledger.app / Demo@1234`n" -ForegroundColor Green
Set-Location $Backend
& $VenvPy -m uvicorn app.main:app --host 127.0.0.1 --port $Port
