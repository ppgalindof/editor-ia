#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path -LiteralPath $compiler)) {
    $compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework\v4.0.30319\csc.exe'
}
$folder = Join-Path $PSScriptRoot 'dist'
$null = New-Item -ItemType Directory -Path $folder -Force
$exe = Join-Path $folder 'EditorIA.exe'
$options = @('/nologo', '/target:winexe', '/optimize+', '/codepage:65001', "/out:$exe",
    '/reference:System.Windows.Forms.dll', '/reference:System.Drawing.dll',
    "/resource:$PSScriptRoot\automatico.ps1,automatico.ps1", "/resource:$PSScriptRoot\editar.ps1,editar.ps1",
    (Join-Path $PSScriptRoot 'desktop\EditorIA.cs'))
& $compiler @options
if ($LASTEXITCODE -ne 0) { throw 'Falha na compilacao do Editor IA.' }
Get-Item -LiteralPath $exe
