#Requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Transcricao,
    [Parameter(Mandatory)][string]$Plano,
    [string]$Saida,
    [string]$FilmCraft = $env:FILMCRAFT_CLI,
    [ValidateSet(24, 25, 30, 50, 60)][int]$Fps = 30,
    [ValidateRange(16, 3840)][int]$Largura = 1920,
    [ValidateRange(16, 2160)][int]$Altura = 1080,
    [ValidateRange(1, 86400)][int]$TempoLimite = 1800,
    [switch]$Validar
)
$ErrorActionPreference = 'Stop'

function Read-JsonFile([string]$Path) {
    Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json -ErrorAction Stop
}

function Test-Number($Value) {
    $Value -is [int] -or $Value -is [long] -or $Value -is [double] -or $Value -is [decimal]
}

function Assert-Id($Value) {
    if ($Value -isnot [string] -or $Value -cnotmatch '^[A-Za-z0-9_-]+$') {
        throw "ID invalido: '$Value'. Use letras ASCII, numeros, hifen ou sublinhado."
    }
}

$manifestPath = (Resolve-Path -LiteralPath $Transcricao).ProviderPath
$manifest = Read-JsonFile $manifestPath
$plan = Read-JsonFile $Plano
if ($plan.schemaVersion -isnot [int] -or $plan.schemaVersion -ne 1 -or
    $plan.cuts -isnot [array] -or $plan.cuts.Count -eq 0) {
    throw 'O plano exige schemaVersion 1 e um array cuts com pelo menos um corte.'
}
if ($manifest.videos -isnot [array] -or $manifest.videos.Count -eq 0) {
    throw 'A transcricao exige um array videos com pelo menos uma fonte.'
}
if ($Largura % 2 -ne 0 -or $Altura % 2 -ne 0) {
    throw 'A largura e a altura devem ser pares para exportar em H.264.'
}

$ticksPerSecond = 254016000000L
$ticksPerFrame = [long]($ticksPerSecond / $Fps)
$videos = [System.Collections.Generic.Dictionary[string,object]]::new([StringComparer]::Ordinal)
foreach ($video in $manifest.videos) {
    Assert-Id $video.id
    if ($videos.ContainsKey($video.id) -or $video.path -isnot [string] -or
        [string]::IsNullOrWhiteSpace($video.path) -or $video.segments -isnot [array] -or
        $video.segments.Count -eq 0) {
        throw "Fonte duplicada ou invalida: '$($video.id)'."
    }
    $path = $video.path
    if (-not [IO.Path]::IsPathRooted($path)) {
        $path = Join-Path (Split-Path -Parent $manifestPath) $path
    }
    $path = [IO.Path]::GetFullPath($path)
    if ([IO.Path]::GetExtension($path) -notin @('.mp4', '.mov', '.mkv', '.webm', '.m4v', '.avi')) {
        throw "Extensao de video invalida: '$path'."
    }
    $segments = [System.Collections.Generic.Dictionary[string,object]]::new([StringComparer]::Ordinal)
    foreach ($segment in $video.segments) {
        Assert-Id $segment.id
        if ($segments.ContainsKey($segment.id) -or -not (Test-Number $segment.start) -or
            -not (Test-Number $segment.end) -or $segment.start -lt 0 -or
            $segment.end -le $segment.start -or $segment.end -gt 86400 -or
            $segment.text -isnot [string] -or [string]::IsNullOrWhiteSpace($segment.text)) {
            throw "Segmento duplicado ou invalido: '$($video.id)/$($segment.id)'."
        }
        $segments.Add($segment.id, $segment)
    }
    $videos.Add($video.id, @{ Path = $path; Segments = $segments })
}

$position = 0L
$cuts = @(foreach ($cut in $plan.cuts) {
    Assert-Id $cut.video
    Assert-Id $cut.segment
    if (-not $videos.ContainsKey($cut.video) -or -not $videos[$cut.video].Segments.ContainsKey($cut.segment)) {
        throw "Corte referencia um segmento inexistente: '$($cut.video)/$($cut.segment)'."
    }
    $video = $videos[$cut.video]
    if (-not [IO.File]::Exists($video.Path)) {
        throw "Video ausente: '$($video.Path)'."
    }
    $segment = $video.Segments[$cut.segment]
    $start = [long][Math]::Ceiling([decimal]$segment.start * $ticksPerSecond)
    $end = [long][Math]::Floor([decimal]$segment.end * $ticksPerSecond)
    $duration = [long]([Math]::Floor(($end - $start) / $ticksPerFrame) * $ticksPerFrame)
    if ($duration -lt $ticksPerFrame) {
        throw "Segmento menor que um quadro: '$($cut.video)/$($cut.segment)'."
    }
    [pscustomobject]@{ Video = $cut.video; Start = $start; End = $end; Duration = $duration; Position = $position }
    $position += $duration
})
$summary = [ordered]@{ cortes = $plan.cuts.Count; duracaoSegundos = $position / $ticksPerSecond }
if ($Validar) {
    [pscustomobject]$summary
    return
}
if ([string]::IsNullOrWhiteSpace($Saida)) { throw 'Informe -Saida com o caminho de uma pasta nova.' }
$destination = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Saida)
if (Test-Path -LiteralPath $destination) { throw "A saida ja existe: '$destination'." }
if (-not $FilmCraft) {
    $installed = Get-Command filmcraft-cli -CommandType Application -ErrorAction SilentlyContinue
    if ($installed) { $FilmCraft = $installed.Source }
    else { $FilmCraft = Join-Path $env:LOCALAPPDATA 'Programs\ArtCraft\FilmCraft\filmcraft-cli.exe' }
}
$executable = (Get-Command $FilmCraft -CommandType Application).Source

function Invoke-Mcp([string]$Method, [hashtable]$Parameters, [switch]$Notification) {
    $request = @{ jsonrpc = '2.0'; method = $Method; params = $Parameters }
    if (-not $Notification) { $request.id = ++$script:requestId }
    $line = $request | ConvertTo-Json -Depth 20 -Compress
    $inputWriter.WriteLine($line)
    if ($Notification) { return }

    do {
        $read = $process.StandardOutput.ReadLineAsync()
        $remaining = ($deadline - [DateTime]::UtcNow).TotalMilliseconds
        if ($remaining -le 0 -or -not $read.Wait([int]$remaining)) {
            throw "Tempo limite excedido no MCP: $Method."
        }
        if ($null -eq $read.Result) { throw "O MCP encerrou durante $Method." }
        $response = $read.Result | ConvertFrom-Json
    } until ($response.id -eq $request.id)
    if ($response.error) { throw "MCP $Method - $($response.error.message)" }
    return $response.result
}

function Invoke-FilmTool([string]$Name, [hashtable]$Arguments) {
    $result = Invoke-Mcp 'tools/call' @{ name = $Name; arguments = $Arguments }
    $body = ($result.content | Where-Object type -eq 'text' | ForEach-Object text) -join "`n"
    if ($result.isError) { throw "FilmCraft $($Arguments.id) - $body" }
    if ($result.structuredContent) { return $result.structuredContent }
    return ($body | ConvertFrom-Json)
}

function Invoke-FilmCommand([string]$Id, [hashtable]$Parameters) {
    Invoke-FilmTool 'command_run' @{ id = $Id; params = $Parameters }
}

$process = [Diagnostics.Process]::new()
$process.StartInfo.FileName = $executable
$process.StartInfo.Arguments = 'mcp'
$process.StartInfo.UseShellExecute = $false
$process.StartInfo.RedirectStandardInput = $true
$process.StartInfo.RedirectStandardOutput = $true
$process.StartInfo.StandardOutputEncoding = [Text.Encoding]::UTF8
$script:requestId = 0
$started = $false
$inputWriter = $null
try {
    $started = $process.Start()
    $inputWriter = [IO.StreamWriter]::new($process.StandardInput.BaseStream, [Text.UTF8Encoding]::new($false))
    $inputWriter.AutoFlush = $true
    $deadline = [DateTime]::UtcNow.AddSeconds($TempoLimite)
    $session = Invoke-Mcp 'initialize' @{
        protocolVersion = '2025-06-18'; capabilities = @{}
        clientInfo = @{ name = 'editor-ia'; version = '0.1.0' }
    }
    if ($session.protocolVersion -notin @('2024-11-05', '2025-03-26', '2025-06-18', '2025-11-25')) {
        throw "Versao MCP incompativel: $($session.protocolVersion)"
    }
    Invoke-Mcp 'notifications/initialized' @{} -Notification
    $null = Invoke-FilmCommand 'file.newSequence' @{
        name = 'Editor IA'; width = $Largura; height = $Altura; fps = $Fps; video = 1; audio = 1
    }
    $items = [System.Collections.Generic.Dictionary[string,object]]::new([StringComparer]::Ordinal)
    foreach ($cut in $cuts) {
        if (-not $items.ContainsKey($cut.Video)) {
            $media = Invoke-FilmTool 'media_import' @{ paths = @($videos[$cut.Video].Path) }
            if ($media.errors.Count -gt 0 -or $media.items.Count -ne 1) {
                throw "Falha ao importar '$($cut.Video)': $($media.errors | ConvertTo-Json -Compress)."
            }
            $items.Add($cut.Video, $media.items[0])
        }
    }
    $project = Invoke-FilmTool 'project_inspect' @{}
    foreach ($cut in $cuts) {
        $itemId = $items[$cut.Video]
        $item = $project.root.children | Where-Object item -eq $itemId
        if (-not $item -or $item.type -ne 'Movie' -or $item.duration -lt $cut.End) {
            throw "Fonte nao e video ou o intervalo excede sua duracao: '$($cut.Video)'."
        }
        $placement = Invoke-FilmCommand 'timeline.place' @{
            item = $itemId; track = 'V1'; audioTrack = 'A1'; time = $cut.Position
            sourceIn = $cut.Start; duration = $cut.Duration; video = $true; audio = $true
        }
        if ($placement.clips.Count -ne 2) { throw "Esperava video e audio em '$($cut.Video)'." }
    }
    $timeline = Invoke-FilmTool 'sequence_inspect' @{}
    $videoClips = @($timeline.video[0].items | Sort-Object start)
    $audioClips = @($timeline.audio[0].items | Sort-Object start)
    if ($timeline.durationFrames -ne ($position / $ticksPerFrame) -or
        $videoClips.Count -ne $plan.cuts.Count -or $audioClips.Count -ne $plan.cuts.Count) {
        throw 'A sequencia diverge do plano.'
    }
    for ($index = 0; $index -lt $plan.cuts.Count; $index++) {
        $cut = $cuts[$index]
        foreach ($clip in @($videoClips[$index], $audioClips[$index])) {
            if ($clip.item -ne $items[$cut.Video] -or $clip.start -ne $cut.Position -or
                $clip.sourceIn -ne $cut.Start -or $clip.duration -ne $cut.Duration) {
                throw "Posicao ou intervalo divergente no corte $($index + 1)."
            }
        }
    }
    $null = Invoke-FilmCommand 'clip.fitToFrame' @{ clips = @($videoClips | ForEach-Object clip) }
    if (Test-Path -LiteralPath $destination) { throw "A saida ja existe: '$destination'." }
    $null = New-Item -ItemType Directory -Path $destination
    $projectPath = Join-Path $destination 'edicao.fcproj'
    $moviePath = Join-Path $destination 'edicao.mp4'
    $null = Invoke-FilmCommand 'file.saveAs' @{ path = $projectPath }
    if (-not [IO.File]::Exists($projectPath)) { throw 'O FilmCraft nao gravou o projeto.' }
    $export = Invoke-FilmCommand 'file.exportMedia' @{
        path = $moviePath; format = 'h264'; range = 'entire'; audio = $true; wait = $true
    }
    if ($export.offlineMedia.Count -gt 0 -or -not [IO.File]::Exists($moviePath) -or
        (Get-Item -LiteralPath $moviePath).Length -eq 0) {
        throw 'A exportacao esta incompleta. Confira os arquivos na pasta de saida.'
    }
    $summary.projeto = $projectPath
    $summary.video = $moviePath
    $summary.avisos = @($export.warnings)
    [pscustomobject]$summary
}
finally {
    if ($started -and -not $process.HasExited) { $process.Kill(); $process.WaitForExit() }
    if ($inputWriter) { $inputWriter.Dispose() }
    $process.Dispose()
}
