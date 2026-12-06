param([switch]$Install)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'
$python = Join-Path $root '.venv/Scripts/python.exe'
if (!(Test-Path -LiteralPath (Join-Path $root '.env'))) { Copy-Item -LiteralPath (Join-Path $root '.env.example') -Destination (Join-Path $root '.env') }
if ($Install) {
    Push-Location $root
    try {
        if (!(Test-Path -LiteralPath $python)) { uv venv .venv --python 3.13; if ($LASTEXITCODE) { throw 'No se pudo crear el entorno Python' } }
        uv pip install --python $python -r backend/requirements.lock.txt
        if ($LASTEXITCODE) { throw 'Falló instalación Python' }
        Push-Location $frontend
        try { npm.cmd ci; if ($LASTEXITCODE) { throw 'Falló npm ci' }; npm.cmd run build; if ($LASTEXITCODE) { throw 'Falló build' } } finally { Pop-Location }
    } finally { Pop-Location }
}
if (!(Test-Path -LiteralPath $python)) { throw 'Ejecutar con -Install para preparar las dependencias' }
foreach ($port in @(8000,3000)) { if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) { throw "Puerto $port ocupado. Si Pulse ya está iniciado, abrí http://127.0.0.1:3000" } }
Push-Location $backend
try { & $python -m alembic upgrade head; if ($LASTEXITCODE) { throw 'Falló la migración' } } finally { Pop-Location }
$logs = Join-Path $root '.local'
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$api = Start-Process -FilePath $python -ArgumentList '-m uvicorn app.main:app --host 127.0.0.1 --port 8000' -WorkingDirectory $backend -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'api.log') -RedirectStandardError (Join-Path $logs 'api.error.log')
$apiReady = $false
for ($attempt=0;$attempt -lt 30;$attempt++) {
    try { $response=Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 1; if($response.StatusCode -eq 200){$apiReady=$true;break} } catch { Start-Sleep -Milliseconds 500 }
}
if (!$apiReady) { Stop-Process -Id $api.Id -ErrorAction SilentlyContinue; throw "API sin respuesta; revisar $logs" }
$worker = Start-Process -FilePath $python -ArgumentList '-m app.worker' -WorkingDirectory $backend -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'worker.log') -RedirectStandardError (Join-Path $logs 'worker.error.log')
$node = (Get-Command node.exe).Source
$next = Join-Path $frontend 'node_modules/next/dist/bin/next'
$web = Start-Process -FilePath $node -ArgumentList @("`"$next`"",'start','--hostname','127.0.0.1') -WorkingDirectory $frontend -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'web.log') -RedirectStandardError (Join-Path $logs 'web.error.log')
@(@{id=$api.Id;executable=$python},@{id=$worker.Id;executable=$python},@{id=$web.Id;executable=$node;match=$next}) | ConvertTo-Json | Set-Content -Encoding UTF8 -LiteralPath (Join-Path $logs 'processes.json')
$ready = $false
for ($attempt=0;$attempt -lt 30;$attempt++) {
    try { $response=Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:3000/api/health' -TimeoutSec 1; if($response.StatusCode -eq 200){$ready=$true;break} } catch { Start-Sleep -Milliseconds 500 }
}
if (!$ready) { throw "No respondió Pulse; revisar $logs" }
Write-Host 'Pulse iniciado: http://127.0.0.1:3000'
Write-Host "API: http://127.0.0.1:8000/docs | logs: $logs"
Write-Host 'Para detener: powershell -ExecutionPolicy Bypass -File .\scripts\stop.ps1'
