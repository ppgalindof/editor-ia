[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('pregador','cinematografico','historico')][string]$Modelo,
    [Parameter(Mandatory)][string]$Imagem,
    [Parameter(Mandatory)][string[]]$Chamada,
    [string]$Contexto,
    [string]$Saida = 'thumbnail.jpg',
    [ValidateRange(0,1)][double]$FocoX = 0.5,
    [ValidateRange(0,1)][double]$FocoY = 0.35,
    [ValidateRange(1,4)][double]$Zoom = 1
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
if ($Chamada.Count -lt 1 -or $Chamada.Count -gt 3) {
    throw 'Use uma a três linhas de chamada.'
}
if ($Saida -notmatch '\.jpe?g$') { throw 'Use extensão .jpg ou .jpeg.' }
$imagePath = (Resolve-Path -LiteralPath $Imagem).Path
$outputPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Saida)
if ($imagePath -eq $outputPath) { throw 'Escolha um caminho de saída diferente da imagem de origem.' }

$ink = [Drawing.ColorTranslator]::FromHtml('#101010')
$ivory = [Drawing.ColorTranslator]::FromHtml('#F2EBDD')
$gold = [Drawing.ColorTranslator]::FromHtml('#C4A46B')
$red = [Drawing.ColorTranslator]::FromHtml('#742D2D')
$paper = [Drawing.ColorTranslator]::FromHtml('#26201B')
$canvas = [Drawing.Bitmap]::new(1920,1080)
$graphics = [Drawing.Graphics]::FromImage($canvas)
$source = [Drawing.Image]::FromFile($imagePath)
$resources = [Collections.Generic.List[IDisposable]]::new()

function Add-CanvasResource([IDisposable]$resource) {
    $resources.Add($resource)
    return $resource
}

function Draw-CoverImage([Drawing.Rectangle]$destination) {
    $ratio = $destination.Width / $destination.Height
    $cropWidth = [Math]::Min($source.Width, $source.Height * $ratio) / $Zoom
    $cropHeight = $cropWidth / $ratio
    $crop = [Drawing.RectangleF]::new(
        ($source.Width - $cropWidth) * $FocoX, ($source.Height - $cropHeight) * $FocoY,
        $cropWidth, $cropHeight
    )
    $graphics.DrawImage($source, [Drawing.RectangleF]$destination, $crop, [Drawing.GraphicsUnit]::Pixel)
}

function Paint-Layer([int]$x,[int]$y,[int]$width,[int]$height,[Drawing.Color]$color) {
    $brush = Add-CanvasResource ([Drawing.SolidBrush]::new($color))
    $graphics.FillRectangle($brush,$x,$y,$width,$height)
}

function Paint-Gradient([int]$x,[int]$width,[int]$alphaStart,[int]$alphaEnd,[single]$angle=0) {
    # Paint individual columns/rows to keep the transparent edge continuous.
    # GDI+'s gradient brush can leave a visible seam at the rectangle boundary.
    $vertical = $angle -eq 90
    $steps = if ($vertical) { 1080 } else { $width }
    for ($i=0; $i -lt $steps; $i++) {
        $alpha = [int][Math]::Round($alphaStart + ($alphaEnd-$alphaStart)*$i/[Math]::Max(1,$steps-1))
        if ($alpha -eq 0) { continue }
        $brush = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb($alpha,$ink))
        try {
            if ($vertical) { $graphics.FillRectangle($brush,$x,$i,$width,1) }
            else { $graphics.FillRectangle($brush,($x+$i),0,1,1080) }
        }
        finally { $brush.Dispose() }
    }
}

function Draw-Context([int]$x,[int]$y,[int]$maxWidth) {
    if ([string]::IsNullOrWhiteSpace($Contexto)) { return }
    $label = ($Contexto.Trim() -replace '\s+', ' ').ToUpperInvariant()
    for ($size=31; $size -ge 25; $size-=2) {
        $font = [Drawing.Font]::new('Bahnschrift',$size,[Drawing.FontStyle]::Bold,[Drawing.GraphicsUnit]::Pixel)
        if ($graphics.MeasureString($label,$font,3000,$format).Width -le $maxWidth) {
            $null = Add-CanvasResource $font
            $brush = Add-CanvasResource ([Drawing.SolidBrush]::new($gold))
            $graphics.DrawString($label,$font,$brush,$x,$y,$format)
            return
        }
        $font.Dispose()
    }
    Write-Verbose 'Contexto opcional longo demais para a capa. Omitido para preservar a leitura da chamada.'
}

function Draw-Headline([string]$family,[Drawing.FontStyle]$style,[int]$maxSize,[int]$x,[int]$maxWidth,[int]$centerY) {
    for ($size=$maxSize; $size -ge 76; $size-=2) {
        $font = [Drawing.Font]::new($family,$size,$style,[Drawing.GraphicsUnit]::Pixel)
        $largest = ($Chamada | ForEach-Object { $graphics.MeasureString($_,$font,3000,$format).Width } | Measure-Object -Maximum).Maximum
        if ($largest -le $maxWidth) { break }
        $font.Dispose()
    }
    if ($size -lt 76) { throw 'Encurte a chamada ou distribua a frase em mais linhas.' }
    $null = Add-CanvasResource $font
    $lineHeight = [Math]::Round($font.GetHeight($graphics) * 0.93)
    $firstY = $centerY - ($Chamada.Count * $lineHeight) / 2
    $ivoryBrush = Add-CanvasResource ([Drawing.SolidBrush]::new($ivory))
    $goldBrush = Add-CanvasResource ([Drawing.SolidBrush]::new($gold))
    for ($line=0; $line -lt $Chamada.Count; $line++) {
        $brush = $ivoryBrush
        if ($line -eq $Chamada.Count-1 -and $Chamada.Count -gt 1) { $brush = $goldBrush }
        $graphics.DrawString($Chamada[$line],$font,$brush,[single]$x,[single]($firstY+$line*$lineHeight),$format)
    }
}

try {
    $graphics.Clear($ink)
    $graphics.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $graphics.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $graphics.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $format = Add-CanvasResource ([Drawing.StringFormat]([Drawing.StringFormat]::GenericTypographic.Clone()))
    switch ($Modelo) {
        'pregador' {
            Draw-CoverImage ([Drawing.Rectangle]::new(780,0,1140,1080))
            Paint-Gradient 780 540 255 0
            Paint-Gradient 0 1920 0 65 90
            Paint-Layer 119 228 108 6 $gold
            Draw-Context 118 163 740
            Draw-Headline 'Impact' Regular 178 110 895 553
        }
        'cinematografico' {
            Draw-CoverImage ([Drawing.Rectangle]::new(0,0,1920,1080))
            Paint-Gradient 0 1560 230 0
            Paint-Layer 116 233 122 3 $gold
            Draw-Context 114 166 900
            Draw-Headline 'Georgia' Regular 163 104 905 555
        }
        'historico' {
            $graphics.Clear($paper)
            Draw-CoverImage ([Drawing.Rectangle]::new(760,44,1114,992))
            Paint-Gradient 760 570 215 0
            Paint-Layer 55 51 5 978 $red
            Paint-Layer 115 886 145 3 $gold
            Draw-Context 115 192 680
            Draw-Headline 'Georgia' Bold 146 106 620 555
        }
    }
    $encoder = [Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object MimeType -eq 'image/jpeg'
    $options = Add-CanvasResource ([Drawing.Imaging.EncoderParameters]::new(1))
    $options.Param[0] = [Drawing.Imaging.EncoderParameter]::new([Drawing.Imaging.Encoder]::Quality,[long]94)
    $canvas.Save($outputPath,$encoder,$options)
}
finally {
    foreach ($resource in $resources) { $resource.Dispose() }
    $graphics.Dispose()
    $canvas.Dispose()
    $source.Dispose()
}
Get-Item -LiteralPath $outputPath
