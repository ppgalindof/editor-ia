# Ambiente isolado do transcritor. Execute na raiz do projeto.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$venv = Join-Path $root '.local\youtube-env'
$python = Join-Path $venv 'Scripts\python.exe'
if ($args[0] -eq 'instalar') {
    if (!(Test-Path -LiteralPath $python)) {
        $base = $env:EDITOR_PYTHON
        if (!$base) {
            $base = Join-Path $root '..\transcritor\.local\Python313\python.exe'
            if (!(Test-Path -LiteralPath $base)) { $base = 'python' }
        }
        & $base -m venv $venv
        if ($LASTEXITCODE) { exit $LASTEXITCODE }
    }
    & $python -m pip install --disable-pip-version-check -r "$PSScriptRoot\requirements-youtube.txt"
    exit $LASTEXITCODE
}
if (!(Test-Path -LiteralPath $python)) { throw 'Execute ./scr/youtube.ps1 instalar' }
$prevPath = $env:Path
try {
    $env:Path += ";$HOME\AppData\Local\Programs\Stremio"
    & $python -E -s -X utf8 -B "$PSScriptRoot\youtube.py" @args
    $code = $LASTEXITCODE
} finally {
    $env:Path = $prevPath
}
exit $code
