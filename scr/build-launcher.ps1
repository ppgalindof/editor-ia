# Gera o executável local com o PyInstaller do Python de produção.
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$base=Join-Path $root '..\transcritor'
$python=$env:EDITOR_PYTHON
if (!$python) {
    $python=Join-Path $base '.local\Python313\python.exe'
    if (!(Test-Path -LiteralPath $python)) { $python='python' }
}
$previous=$env:PYTHONPATH
$previousPath=$env:Path
$cache=$env:PYINSTALLER_CONFIG_DIR
try {
    if (!$env:EDITOR_PYTHON -and $python -ne 'python') {
        $env:PYTHONPATH="$base\.venv\Lib\site-packages;$previous"
        $env:Path="$base\cuda;$previousPath"
    }
    $env:PYINSTALLER_CONFIG_DIR=Join-Path $root '.local/pyinstaller-cache'
    $icon=Join-Path $PSScriptRoot 'editor-ia.ico'
    & $python -m PyInstaller --noconfirm --onefile --windowed --name EditorIA --icon $icon --add-data "${icon}:." --distpath $root --workpath "$root/.local/launcher-build" --specpath "$root/.local/launcher-build" "$PSScriptRoot/launcher.py"
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    $test=Join-Path $root ".local/launcher-selftest-$([Guid]::NewGuid().ToString('N')).json"
    & "$root/EditorIA.exe" --self-test $test | Out-Null
    if (!(Test-Path -LiteralPath $test)) { throw 'Falha no autoteste do executável.' }
    Get-Content -LiteralPath $test
} finally {
    $env:PYTHONPATH=$previous
    $env:Path=$previousPath
    $env:PYINSTALLER_CONFIG_DIR=$cache
}
