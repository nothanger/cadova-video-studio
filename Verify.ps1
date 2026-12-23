param(
    [string]$SpeechFile,
    [ValidateSet('auto','cpu','cuda')][string]$Device='auto',
    [string]$Model='tiny'
)
$ErrorActionPreference = 'Stop'
if ($SpeechFile) { $SpeechFile = (Resolve-Path -LiteralPath $SpeechFile).Path }
Set-Location $PSScriptRoot
$python = '.\.venv\Scripts\python.exe'
if (!(Test-Path $python)) { throw 'Lancer Install.ps1 avant la verification.' }
foreach ($tool in 'ffmpeg','ffprobe') {
    Get-Command $tool -ErrorAction Stop | Out-Null
}
if (Test-Path package.json) {
& npm.cmd run build
if ($LASTEXITCODE -ne 0) { throw 'Compilation impossible.' }
} elseif (!(Test-Path 'dist\index.html')) { throw 'Interface absente.' }
$env:HF_HUB_OFFLINE = '1'
& $python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw 'Tests locaux en echec.' }
& $python -c "import ctranslate2 as ct; print('GPU CUDA visibles :',ct.get_cuda_device_count())"
if ($LASTEXITCODE -ne 0) { Write-Warning 'Detection CUDA indisponible.' }
if ($SpeechFile) {
    $env:CADOVA_DEVICE = $Device
    $env:CADOVA_MODEL = $Model
    & $python -c "import engine,sys; words,device=engine.transcribe(sys.argv[1],print); print(device,len(words),'mots'); sys.exit(0 if words else 1)" $SpeechFile
    if ($LASTEXITCODE -ne 0) { throw 'Aucune parole reconnue ou moteur indisponible.' }
} else {
    Write-Host 'Transcription reelle ignoree. Utiliser -SpeechFile avec un court extrait parle.'
}
