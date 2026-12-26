# Instalação e migração no Windows

Os comandos usam PowerShell na raiz do clone. A instalação pode usar um ambiente Python próprio, mesmo sem o projeto vizinho `transcritor`.

Se o PowerShell bloquear os scripts locais, execute `Set-ExecutionPolicy -Scope Process RemoteSigned` no terminal atual. A configuração vale apenas enquanto esse terminal estiver aberto e respeita políticas administradas da máquina.

## 1. Preparar os programas

| Programa | Uso |
| --- | --- |
| Git e Python 3.11 ou 3.12 de 64 bits com pip, venv e Tkinter | Clonar, rodar o worker e abrir ou empacotar o aplicativo. |
| `ffmpeg.exe`, `ffprobe.exe` e `curl.exe` no PATH | Ler, converter e validar mídia e obter gravações. O render legado exige FFmpeg com libass e uma GPU NVIDIA com NVENC. |
| Codex CLI autenticado e disponível como `codex` | Decisões editoriais automáticas e montagem pelo MCP. |
| DaVinci Resolve Studio com `ResolveMCP.exe` | Montagem Fusion, projetos editáveis e exportação padrão. A integração busca o aplicativo no caminho padrão da Blackmagic Design. |
| Microsoft Edge | Opcional para páginas do SermonAudio que exigem um navegador. |

Confira os comandos no mesmo PowerShell em que vai iniciar o editor.

```powershell
Get-Command git, py, ffmpeg, ffprobe, curl.exe, codex
ffmpeg -version
ffprobe -version
codex --version
codex login
```

Abra o Resolve Studio uma primeira vez, conclua sua configuração e permita scripting externo em modo **Local** nas preferências do aplicativo. O worker espera `Resolve.exe`, `ResolveMCP.exe` e `fusionscript.dll` em `%ProgramFiles%\Blackmagic Design\DaVinci Resolve`, e os módulos de scripting em `%ProgramData%\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Modules`. O worker configura o MCP para a chamada editorial.

## 2. Preparar o ambiente do clone

```powershell
py -3.12 -m venv .venv
$env:EDITOR_PYTHON = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $env:EDITOR_PYTHON -m pip install -r .\scr\requirements.txt
& $env:EDITOR_PYTHON -c 'import tkinter, faster_whisper, numpy; print(tkinter.TkVersion)'
New-Item -ItemType Directory -Force .local | Out-Null
Copy-Item -LiteralPath .\config\pipeline.example.json -Destination .\.local\pipeline-config.json
```

Use o comando de cópia na primeira instalação. Ao abrir outro terminal, defina `EDITOR_PYTHON` novamente. Também é possível ativar a venv e usar o `python` do PATH quando o projeto vizinho `transcritor` estiver ausente.

Edite `.local/pipeline-config.json`. Use `"editorial_mode": "codex"` para automatizar decisões ou `"editorial_mode": "manual"` para receber os contratos e preencher as decisões. A montagem pelo backend `resolve_mcp` usa a CLI mesmo com os contratos preenchidos manualmente. Mantenha `"publish": false` até vincular o canal. O aplicativo tem uma caixa de publicação própria e envia a escolha explicitamente ao pipeline.

Para transcrever sem CUDA, defina `"whisper_cpu": true`. Na primeira transcrição, o faster-whisper pode baixar o modelo `base`. Para trabalhar offline, configure `whisper_model` com o caminho do modelo já baixado. Para links do SermonAudio que exigem Edge, execute `./scr/instalar-navegador.ps1` uma vez. Para publicar, siga o [guia de conexão do YouTube](youtube.md).

## 3. Verificar e abrir

```powershell
./scr/pipeline.ps1 --help
& $env:EDITOR_PYTHON -m pip check
# Dependências dos testes offline de capa e agenda do YouTube.
& $env:EDITOR_PYTHON -m pip install 'Pillow>=11' 'tzdata>=2025.1'
& $env:EDITOR_PYTHON -B -m unittest discover -s tests -v
& $env:EDITOR_PYTHON -B .\scr\launcher.py
```

Para gerar o executável na raiz, instale PyInstaller no mesmo ambiente. Compile com o aplicativo fechado.

```powershell
& $env:EDITOR_PYTHON -m pip install 'pyinstaller==6.16.0'
./scr/build-launcher.ps1
Start-Process .\EditorIA.exe
```

O build roda um autoteste de CLI e dependências. O executável usa o Python de produção. Para abri-lo por atalho ou pelo Explorer com a venv, configure `EDITOR_PYTHON` como variável de ambiente do usuário, apontando para o caminho absoluto de `.venv\Scripts\python.exe` deste clone.

No primeiro teste de edição, use um arquivo local autorizado e desmarque **Agendar vídeo principal e Short no YouTube após a validação**. Para acompanhar as etapas ou retomar uma pendência, consulte a [operação de produção](operacao-producao.md).

## Levar produções para outra máquina

Um clone novo basta para continuar o desenvolvimento ou iniciar um job. Para migrar trabalhos existentes, encerre a edição e aguarde ou interrompa o worker antes de copiar o backup.

| Caminho local | O que levar |
| --- | --- |
| `midia/` e `target/` | Gravações, transcrições, artes, planos, material de origem e projetos exportados. Inclua também arquivos de origem fora do repositório. |
| `exports/`, `shorts/`, `thumbnails/` e `metadados/` | Entregas finais, capas e textos. |
| `.local/pipeline/jobs/` e `.local/pipeline-config.json` | Fila, decisões e checkpoints. Confira os caminhos registrados no job antes de retomá-lo. |
| `.local/acervo.sqlite3` | Catálogo. Copie junto os arquivos cadastrados, preservando seus caminhos relativos ao repositório. |
| `.local/arquivo-historico/` | Opcional. Guarde aqui os arquivos locais das primeiras edições, como os conteúdos de `edicao/`, `english/`, `entrega/` e `motion graphics/`. |
| `.local/youtube/` | Registros de publicação e token. Guarde o backup em local privado. Autorize novamente no computador novo e reconcilie os registros antes de retomar um envio. |
| Biblioteca de projetos do Resolve | Exporte os projetos ou faça backup da biblioteca. Importe os projetos e religue a mídia se o caminho mudou. |

Use o mesmo caminho absoluto para o clone e para as fontes quando quiser retomar jobs existentes. O estado e os manifestos do Resolve guardam caminhos absolutos. Se precisar mudar de caminho, verifique o estado e os recibos antes de retomar. Um job novo com outro ID pode reaproveitar as fontes copiadas quando os checkpoints antigos dependem da instalação anterior.

Recrie a venv, o executável e as dependências do navegador e do YouTube no destino. Para consultar ou reexecutar receitas anteriores, veja o [arquivo de exemplos](../exemplos/README.md).
