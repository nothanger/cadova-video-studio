param([ValidateSet('auto','cpu','cuda')][string]$Device='auto', [string]$Model='tiny')
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (!(Test-Path '.\.venv\Scripts\python.exe') -or !(Test-Path 'dist\index.html')) {
    throw 'Executez Install.ps1 avant le lancement.'
}
$env:CADOVA_DEVICE = $Device
$env:CADOVA_MODEL = $Model
$env:HF_HUB_OFFLINE = '1'
Write-Host 'Cadova Video Studio - http://127.0.0.1:8765 - Ctrl+C pour arreter'
& .\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8765
if ($LASTEXITCODE -ne 0) { throw 'Echec du serveur local.' }
