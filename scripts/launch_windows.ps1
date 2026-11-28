$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$VenvPython = Join-Path (Get-Location) '.venv\Scripts\python.exe'
if (!(Test-Path $VenvPython)) { throw 'Run scripts/setup_windows.ps1 first; the virtual environment is missing.' }
& $VenvPython -m streamlit run app.py
if ($LASTEXITCODE -ne 0) { throw 'Dashboard exited with an error. Review the terminal output.' }
