$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$base=Join-Path $root '..\transcritor'
$python=$env:EDITOR_PYTHON
if (!$python) { $python=Join-Path $base '.local\Python313\python.exe' }
if (!(Test-Path -LiteralPath $python)) { $python='python' }
$prev=$env:PYTHONPATH
try {
    if (!$env:EDITOR_PYTHON -and $python -ne 'python') { $env:PYTHONPATH="$base\.venv\Lib\site-packages;$prev" }
    & $python -m pip install --disable-pip-version-check --target "$root/.local/browser-deps" 'playwright==1.66.1'
    exit $LASTEXITCODE
} finally { $env:PYTHONPATH=$prev }
