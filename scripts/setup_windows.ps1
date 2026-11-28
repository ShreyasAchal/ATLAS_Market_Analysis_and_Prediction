param([string]$Python = 'python', [switch]$SkipKeys)
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

function Invoke-Checked {
    param([string]$Executable, [string[]]$Arguments)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed (exit $LASTEXITCODE). Setup stopped; see the error above." }
}

try {
    Invoke-Checked $Python @('--version')
} catch {
    throw 'A working Python installation was not found. Install Python 3.12 from python.org, reopen VS Code and retry, or pass -Python with its full executable path.'
}

$VenvPython = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
if (!(Test-Path $VenvPython)) { Invoke-Checked $Python @('-m', 'venv', '.venv') }
Invoke-Checked $VenvPython @('--version')
Invoke-Checked $VenvPython @('-m', 'pip', 'install', '-r', 'requirements-tested.txt')
Invoke-Checked $VenvPython @('-m', 'pip', 'install', '-e', '.[dev]')
if (!$SkipKeys) { Invoke-Checked $VenvPython @('-m', 'atlas.cli', 'setup') }
Invoke-Checked $VenvPython @('-m', 'atlas.cli', 'collect')
Invoke-Checked $VenvPython @('-m', 'atlas.cli', 'train')
Invoke-Checked $VenvPython @('-m', 'atlas.cli', 'train-short')
Invoke-Checked $VenvPython @('-m', 'atlas.cli', 'update')
Write-Host 'Setup complete. Launch with: .\.venv\Scripts\python.exe -m streamlit run app.py'
Write-Host 'V2.2 outlooks are ready. Update again using the developer dashboard button.'
