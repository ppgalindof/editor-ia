param([Parameter(Mandatory)][string]$Request)
$ErrorActionPreference='Stop'
$data=Get-Content -LiteralPath $Request -Raw -Encoding UTF8 | ConvertFrom-Json
& "$PSScriptRoot/render-thumbnail.ps1" -Modelo $data.template -Imagem $data.image -Chamada @($data.headline) -Contexto $data.context -FocoX $data.focus_x -FocoY $data.focus_y -Zoom $data.zoom -Saida $data.output
