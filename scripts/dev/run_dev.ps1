<#!
 Script: scripts/dev/run_dev.ps1
 Uso:  ./scripts/dev/run_dev.ps1
 Objetivo: Levantar la app Flask en modo desarrollo asegurando entorno virtual y variables básicas.
#>
$ErrorActionPreference = 'Stop'
Write-Host '== SoftManage :: entorno desarrollo ==' -ForegroundColor Cyan
if (!(Test-Path '.venv')) { Write-Host 'Creando entorno virtual (.venv)...'; python -m venv .venv }
$activate = Join-Path (Resolve-Path '.venv').Path 'Scripts\Activate.ps1'
. $activate
if (-not (Get-Command flask -ErrorAction SilentlyContinue)) {
    Write-Host 'Instalando dependencias (requirements.txt)...'
    python -m pip install --upgrade pip | Out-Null
    pip install -r requirements.txt
}
if (-not $env:FLASK_SECRET) { $env:FLASK_SECRET = 'dev-secret-change' }
if (-not $env:EMAIL_DOMAIN) { $env:EMAIL_DOMAIN = 'empresa.com' }
$env:FLASK_APP = 'app.py'
$env:FLASK_ENV = 'development'
Write-Host 'Iniciando aplicación...'
python app.py
