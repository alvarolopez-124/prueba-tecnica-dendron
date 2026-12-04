# Levanta base de datos, API y frontend con Docker y abre el navegador.
# Uso:  .\iniciar.ps1                  (o .\iniciar.ps1 -SinNavegador)
param([switch]$SinNavegador)

# No uso 'Stop': en PowerShell 5.1 convierte en error cualquier cosa que docker
# escriba por stderr y el script se cortaba sin llegar a los mensajes de abajo.
# Los fallos de docker los miro con $LASTEXITCODE
$ErrorActionPreference = 'Continue'
Set-Location $PSScriptRoot

$web = if ($env:WEB_PORT) { $env:WEB_PORT } else { '3000' }
$api = if ($env:API_PORT) { $env:API_PORT } else { '8000' }

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Host 'No encuentro Docker. Instálalo (Docker Desktop) o sigue los pasos sin Docker del README.' -ForegroundColor Red
    exit 1
}
cmd /c "docker info >nul 2>&1"
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Docker está instalado pero no arrancado. Abre Docker Desktop, espera a que termine de arrancar y vuelve a ejecutar este script.' -ForegroundColor Red
    exit 1
}

Write-Host 'Construyendo y arrancando (la primera vez tarda unos minutos)...'
# Sin esto BuildKit mete en cada build una atestación con la hora, la imagen
# cambia aunque no cambie nada y cada vez que lanzabas el script se recreaban
# api y web, cortando lo que estuviera haciendo quien tuviera la web abierta
$env:BUILDX_NO_DEFAULT_ATTESTATIONS = '1'
docker compose up -d --build --wait
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Algo ha fallado al arrancar. Mira los logs con: docker compose logs' -ForegroundColor Red
    exit 1
}

Write-Host ''
Write-Host "Listo." -ForegroundColor Green
Write-Host "  Aplicación:          http://localhost:$web"
Write-Host "  API:                 http://localhost:$api"
Write-Host "  Documentación API:   http://localhost:$api/docs"
Write-Host ''
Write-Host 'Para pararlo todo: docker compose down'

if (-not $SinNavegador) { Start-Process "http://localhost:$web" }
