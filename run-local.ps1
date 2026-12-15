param([ValidateSet('start','status','stop')][string]$Action='start',[switch]$NoBrowser)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = '.\.venv\Scripts\python.exe'
if (!(Test-Path $python)) {
    if ($Action -ne 'start') { Write-Output 'Not installed'; exit 0 }
    python -m venv .venv
    if ($LASTEXITCODE) { throw 'Install Python 3.11+ with pip and add it to PATH.' }
}
if ($Action -eq 'start') {
    $hash = (Get-FileHash requirements.txt).Hash
    if (!(Test-Path .venv/installed) -or (Get-Content .venv/installed) -ne $hash) {
        & $python -m pip install --disable-pip-version-check -r requirements.txt
        if ($LASTEXITCODE) { throw 'Dependency installation failed' }
        Set-Content .venv/installed $hash
    }
}
if ($NoBrowser) { & $python launch.py $Action --no-browser }
else { & $python launch.py $Action }
exit $LASTEXITCODE