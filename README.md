# Editor IA

O agente lê a transcrição e o briefing, seleciona e ordena as falas e executa a montagem no FilmCraft. Cada execução entrega um projeto editável `edicao.fcproj` e um vídeo H.264/AAC `edicao.mp4`. O plano JSON registra quais trechos foram usados e em que ordem.

## Executável para Windows

Abra `dist/EditorIA.exe`, selecione um vídeo e a transcrição, indique uma pasta de saída nova e clique em **Editar vídeo**. Se usar o FilmCraft portátil, selecione `filmcraft-cli.exe` no aplicativo. A saída inclui o MP4, o projeto editável, o plano e a transcrição normalizada.

| Entrada | Como funciona |
| --- | --- |
| JSON com tempos | Use `segments` do Whisper, uma lista de segmentos ou um manifesto de uma fonte. Cada segmento deve ter `start`, `end` e `text`. |
| TXT com tempos | Escreva uma faixa por trecho, como em [examples/transcricao.txt](examples/transcricao.txt). São aceitos segundos decimais e tempos no estilo SRT. |
| TXT sem tempos | Ative **Usar IA da OpenAI**. O aplicativo obtém os tempos pelo áudio do vídeo e usa o TXT como referência editorial. Esse modo aceita MP4, M4V ou WebM de até 25 MB. |

Com uma transcrição com tempos, o modo local remove o espaço entre os trechos e repetições consecutivas de texto. Para decisões editoriais por IA, defina `OPENAI_API_KEY` no ambiente antes de abrir o aplicativo, marque **Usar IA da OpenAI** e, se quiser, escreva um briefing. O modelo padrão é `gpt-4.1-mini` e pode ser trocado em `EDITOR_IA_MODEL`. O modo envia a transcrição e o briefing à OpenAI. Com TXT sem tempos, também envia o vídeo à API de transcrição. O uso da API pode gerar custos. [API de respostas](https://developers.openai.com/api/reference/resources/responses/methods/create)

Ao abrir, o aplicativo compara a versão instalada do FilmCraft com a publicação estável no GitHub. O aviso mostra a versão instalada e a disponível quando houver atualização. Use **Baixar FilmCraft** para abrir a página oficial e **Verificar atualização** para consultar novamente. A edição local com tempos funciona sem acesso à internet.

Para compilar novamente no Windows, execute na raiz do repositório:

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\build.ps1
```

O build usa o compilador do .NET Framework do Windows e incorpora os scripts no executável.

## Requisitos

- Windows PowerShell 5.1 ou PowerShell 7.
- [FilmCraft CLI](https://github.com/storytold/filmcraft/releases), testado com a versão 0.20.1. No Windows, use o instalador ou extraia o ZIP portátil. O script procura o executável no PATH e depois no local padrão do instalador por usuário. Para outra instalação, informe `-FilmCraft` ou defina `FILMCRAFT_CLI`.
- Um agente de IA com acesso aos arquivos do projeto e ao terminal, como o Codex. O agente toma as decisões editoriais. O script executa o plano por MCP em uma sessão headless local.

## Editar com a IA

1. Coloque os vídeos em `entrada/` e prepare um manifesto seguindo [o exemplo](examples/transcricao.json).
2. Abra este repositório no agente e envie o caminho do manifesto junto com o objetivo editorial. Por exemplo, “Edite os vídeos de `entrada/transcricao.json` em um tutorial de cerca de 45 segundos. Preserve a ordem das etapas, corte falas repetidas e entregue em `saida/tutorial`.”
3. O agente segue [AGENTS.md](AGENTS.md) para gravar o plano e executar a edição. Abra o MP4 para revisar o resultado ou o `.fcproj` no FilmCraft para continuar editando. Mantenha os vídeos de origem disponíveis para o projeto.

## Formato dos arquivos

| Arquivo | Campos |
| --- | --- |
| [Transcrição](examples/transcricao.json) | `videos[]` contém `id`, `path` e `segments[]`. Cada segmento contém `id`, `start`, `end` e `text`. |
| [Plano](examples/plano.json) | `schemaVersion` vale `1`. Cada entrada de `cuts[]` aponta para os IDs `video` e `segment`. A ordem do array define a montagem. |

Use JSON UTF-8, IDs únicos por nível e tempos em segundos relativos ao início de cada vídeo. Os caminhos relativos partem da pasta do manifesto. Para uma transcrição no formato Whisper, use os campos `start`, `end` e `text` de `segments`, atribua um ID a cada trecho e vincule a lista ao vídeo correspondente.

## Reexecutar um plano

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\editar.ps1 -Transcricao examples/transcricao.json -Plano examples/plano.json -Saida saida/tutorial
```

Preencha `entrada/` com os arquivos referenciados e ajuste os tempos à mídia real. No PowerShell 7, use `pwsh` no lugar de `powershell.exe`. A política informada na linha de comando se aplica àquele processo.

- Use `-Validar` para checar o manifesto, o plano e a existência dos vídeos selecionados e calcular a duração sem iniciar o FilmCraft.
- Use `-Largura`, `-Altura` e `-Fps` para definir a sequência. O padrão é 1920 × 1080 a 30 fps. O script arredonda a duração de cada corte para baixo ao quadro inteiro.
- Cada execução precisa de uma pasta de saída nova. Se a exportação falhar depois de o projeto ser salvo, o projeto fica disponível para revisão. Use outra pasta ao tentar novamente.

A versão 0.1.0 monta cortes secos com o vídeo e seu áudio original. A seleção editorial usa o texto e os tempos da transcrição. O FilmCraft verifica a mídia e executa a montagem por MCP via stdio. A compatibilidade dos arquivos depende dos codecs disponíveis no FilmCraft. [Documentação oficial do MCP](https://github.com/storytold/filmcraft/blob/main/docs/agents.md)
