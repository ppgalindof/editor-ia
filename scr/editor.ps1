# Executar na raiz. Configuracao limitada ao processo filho.
$ErrorActionPreference = 'Stop'
$base = Join-Path (Split-Path -Parent $PSScriptRoot) '..\transcritor'
$python = $env:EDITOR_PYTHON
if (!$python) {
    $python = Join-Path $base '.local\Python313\python.exe'
    if (!(Test-Path -LiteralPath $python)) { $python = 'python' }
}
$prevPath, $prevModules, $prevEncoding = $env:Path, $env:PYTHONPATH, $env:PYTHONIOENCODING
try {
    if (!$env:EDITOR_PYTHON -and $python -ne 'python') {
        $env:PYTHONPATH = "$base\.venv\Lib\site-packages;$prevModules"
        $env:Path = "$base\cuda;$prevPath"
    }
    $env:Path += ";$HOME\AppData\Local\Programs\Stremio"
    $env:PYTHONIOENCODING = 'utf-8'
    & $python -B "$PSScriptRoot\editor.py" @args
    $code = $LASTEXITCODE
} finally {
    $env:Path, $env:PYTHONPATH, $env:PYTHONIOENCODING = $prevPath, $prevModules, $prevEncoding
}
exit $code
