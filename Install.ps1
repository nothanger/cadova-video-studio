param([switch]$WithWhisper)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
foreach ($tool in 'py','node','npm.cmd','ffmpeg','ffprobe') {
    Get-Command $tool -ErrorAction Stop | Out-Null
}
function Invoke-Checked {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Echec de $Program (code $LASTEXITCODE)" }
}
Invoke-Checked 'py' @('-3.12','-m','venv','.venv')
$python = '.\.venv\Scripts\python.exe'
Invoke-Checked $python @('-m','pip','install','-r','requirements.txt')
Invoke-Checked 'npm.cmd' @('ci')
Invoke-Checked 'npm.cmd' @('run','build')
if ($WithWhisper) {
    $env:HF_HUB_OFFLINE = "0"
    Invoke-Checked $python @('-c',"from faster_whisper.utils import download_model; download_model('tiny')")
}
Write-Host 'Installation terminee. Lancez .\Start.ps1'
