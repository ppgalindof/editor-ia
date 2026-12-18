# Editor IA — Tomoteros

Fluxo assistido por IA para transformar pregações cristãs em cortes audiovisuais em inglês para YouTube. Integra análise da gravação, seleção narrativa, transcrição com timestamps, ilustração bíblica, motion graphics, mixagem, thumbnail e metadados de publicação.

## Como usar

Abra este projeto no Codex e informe o link de uma pregação ou o caminho do vídeo local. As instruções em [AGENTS.md](AGENTS.md) encaminham as tarefas para as duas skills versionadas.

- [`editar-pregacoes`](skills/editar-pregacoes/SKILL.md) — fluxo completo, da fonte à entrega.
- [`thumbnails-tomoteros`](skills/thumbnails-tomoteros/SKILL.md) — capas com retrato do pregador, cenas bíblicas e composições históricas.

As skills também podem ser instaladas no diretório pessoal de skills do Codex. No Windows, copie cada pasta de `skills/` para `$env:USERPROFILE/.codex/skills/` (ou para `$env:CODEX_HOME/skills/`, se a variável estiver configurada). Ao atualizar uma instalação, confira a versão existente antes de substituir arquivos locais.

## Fluxo de produção

1. Obter a gravação pela opção de download disponibilizada pela fonte e confirmar os créditos.
2. Transcrever e analisar a pregação integral, mapeando fala, argumentos, referências bíblicas e timestamps.
3. Selecionar um corte coerente de 5 a 10 minutos, quando a mensagem sustentar essa duração.
4. Criar a montagem, ilustrar as falas com imagens novas, desenvolver versículos animados e tratar cor e áudio.
5. Gerar thumbnail em inglês, projeto/timeline editável e demais materiais de produção.
6. Renderizar e validar o MP4 em `exports/`. Entregar no chat título, descrição, hashtags e tags.

Os textos públicos são preparados em inglês. A descrição inclui pregador, igreja, título original da pregação, data em que foi pregada e link da fonte.

## Estrutura

| Caminho | Conteúdo |
| --- | --- |
| `AGENTS.md` | Instruções para agentes de edição |
| `skills/` | Skills reutilizáveis |
| `guia-de-estilo.md` | Direção artística do canal |
| `thumbnails/` | Renderizador PowerShell, modelos e guia |
| `motion graphics/` | Catálogo de referências, fontes e licenças |
| `referencias-visuais/` | Ilustrações criadas para o projeto e painel de referências |
| `edicao/`, `english/`, `entrega/` | Materiais da primeira edição |
| `midia/` | Mídia de origem, elementos e materiais por pregação |
| `exports/` | MP4 final e thumbnail prontos para upload |

## Ambiente técnico

O ambiente original é Windows com PowerShell, Python 3.13, NumPy, Faster Whisper para transcrição, FFmpeg com suporte a H.264 NVENC e libass e, quando disponível, DaVinci Resolve Studio. Os scripts PowerShell de thumbnail usam System.Drawing e as fontes instaladas no Windows.

Os scripts de edição atuais são receitas específicas das duas pregações anteriores. Eles documentam as decisões e permitem reproduzi-las com os respectivos arquivos locais. Os caminhos do FFmpeg apontam para a instalação do Stremio do ambiente original, portanto ajuste-os ao instalar em outra máquina. Os scripts de renderização que utilizam NVENC requerem GPU NVIDIA compatível e drivers apropriados. A entrada de palavra/timestamp do Whisper é JSONL, em que cada linha contém uma lista de palavras no formato `[inicio_em_segundos, fim_em_segundos, texto]`.

### What Did Moses See?

Receita da pregação de Johnathan Brown sobre João 1:18, com corte final em inglês de 2min07s. Veja [notas de edição](english/Edit-notes.md), [roteiro](edicao/roteiro.md) e [fontes](edicao/fontes.md).

- `montagem.py` gera os clipes e a transcrição a partir da gravação do pregador, identificada pelo ID no nome do arquivo em Downloads, e de `palavras.jsonl`.
- `finalizar.py` gera a primeira versão e a trilha instrumental.
- `english_edit.py` e `english_titles.py` geram a versão em inglês com transições e tipografia.

Execute os scripts na raiz com os insumos originais disponíveis. O resultado de referência em inglês está em `english/What-Did-Moses-See.mp4` na instalação de produção.

### Why the Church Prays Together

Receita da pregação *Corporate Prayer*, de Jeffrey Homstad, Grace Bible Church of Conway, em 16 de dezembro de 2026, com corte de 6min45s. [Fonte da pregação](https://www.sermonaudio.com/sermons/121726053525542) · [Notas de edição](midia/corporate-prayer/Edit-notes.md).

- `corporate_prayer.py` usa `midia/corporate-prayer/source.mp4`, `transcript.jsonl`, as duas ilustrações na pasta e a referência de luz cadastrada em `motion graphics/fontes.json`. Gera capítulos renderizados, trilha, vídeo final, thumbnail e dados de edição.
- `corporate_prayer_timeline.py` usa os capítulos e a trilha para gerar o XML de timeline compatível.

## Exportação e validação

O padrão é MP4 H.264 High Profile progressivo, YUV 4:2:0, 16:9, Rec. 709 para SDR, AAC-LC estéreo a 48 kHz e Fast Start. Preserve a taxa de quadros da fonte e escolha o bitrate conforme a resolução. [Recomendações do YouTube](https://support.google.com/youtube/answer/1722171).

Verifique duração, sincronia, decodificação integral, níveis de áudio, legibilidade dos versículos e créditos. Para thumbnails, use JPEG de 1920 × 1080 e avalie a chamada a 160 × 90.

## Repositório e arquivos de produção

O Git contém código, documentação, skills, templates, ilustrações produzidas para o projeto e catálogos. Os vídeos originais, renders, transcrições integrais, projetos binários, referência visual de terceiros e demais arquivos locais ignorados ficam na instalação de produção. As galerias podem ter prévias indisponíveis em um clone até que os arquivos de origem sejam recuperados pelo catálogo correspondente. Os materiais de terceiros conservam suas próprias condições de uso.

[Histórico de versões](CHANGELOG.md) · [GitHub](https://github.com/ppgalindof/editor-ia).
