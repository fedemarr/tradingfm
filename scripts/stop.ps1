$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$file = Join-Path $root '.local/processes.json'
if (!(Test-Path -LiteralPath $file)) { Write-Host 'No hay procesos administrados por el script.'; exit }
$items = Get-Content -Encoding UTF8 -Raw -LiteralPath $file | ConvertFrom-Json
foreach ($item in $items) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $($item.id)"
    if ($process -and $process.ExecutablePath -eq $item.executable -and (!$item.match -or $process.CommandLine.Contains($item.match))) {
        Stop-Process -Id $item.id
    }
}
Remove-Item -LiteralPath $file
Write-Host 'Servicios locales de Pulse detenidos.'
