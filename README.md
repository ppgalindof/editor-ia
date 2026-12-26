# Editor IA — Tomoteros

Fluxo assistido por IA para transformar pregações cristãs em cortes audiovisuais em inglês para YouTube. Integra análise da gravação, seleção narrativa, transcrição com timestamps, ilustração bíblica, motion graphics, mixagem, thumbnail e metadados de publicação.

## Como usar

Abra `EditorIA.exe` na raiz para informar um link do SermonAudio ou arquivo local e iniciar o worker Python. O Codex planeja enquadramento, animação, composição, transições e mixagem antes do render. O Python monta e exporta o vídeo principal e o Short no DaVinci Resolve Studio. O Codex revisa as duas exportações em uma etapa editorial antes do agendamento automático. O painel mostra a fila, correções, tokens, cancelamento e retomada. [Operação local](docs/operacao-producao.md) descreve a configuração editorial, permissões, contratos e comandos de terminal.

Abra este projeto no Codex e informe o link de uma pregação ou o caminho do vídeo local. [AGENTS.md](AGENTS.md) encaminha o pedido para as skills necessárias.

- [`tomoteros`](skills/tomoteros/SKILL.md) — coordenação da edição completa até o agendamento e oferta de Short.
- [`editar-pregacoes`](skills/editar-pregacoes/SKILL.md) — seleção, montagem e controle de qualidade.
- [`recursos-visuais`](skills/recursos-visuais/SKILL.md) — imagens licenciadas, versículos e motion graphics.
- [`thumbnails-tomoteros`](skills/thumbnails-tomoteros/SKILL.md) — capas com retrato do pregador, cenas bíblicas e composições históricas.
- [`publicar-youtube`](skills/publicar-youtube/SKILL.md) — metadados, consulta da agenda, upload privado, capa e programação.
- [`shorts`](skills/shorts/SKILL.md) — edição vertical em inglês de até 60 segundos a partir de uma pregação finalizada.

As skills também podem ser instaladas no diretório pessoal de skills do Codex. No Windows, copie cada pasta de `skills/` para `$env:USERPROFILE/.codex/skills/` (ou para `$env:CODEX_HOME/skills/`, se a variável estiver configurada). Ao atualizar uma instalação, confira a versão existente antes de substituir arquivos locais.

## Fluxo de produção

1. Obter a gravação pela opção de download disponibilizada pela fonte e confirmar os créditos.
2. Transcrever e analisar a pregação integral, mapeando fala, argumentos, referências bíblicas e timestamps.
3. Selecionar um corte coerente de 5 a 10 minutos, quando a mensagem sustentar essa duração.
4. Criar a montagem, ilustrar as falas com imagens novas e zoom suave, revelar as palavras pronunciadas sobre as cenas com motion graphics e tratar cor e áudio.
5. Gerar thumbnail em inglês, projeto/timeline editável e demais materiais de produção.
6. Renderizar e validar o MP4 e conferir a capa em `exports/`.
7. Após a [configuração do canal](docs/youtube.md), o fluxo completo agenda a nova edição para o primeiro dia livre a partir de amanhã, às **18h de Brasília**, inclusive fins de semana. Entregar no chat título, descrição, hashtags, tags e o resultado da programação.
8. Depois de confirmar o agendamento, perguntar se o usuário quer criar um Short de até 1 minuto da mesma edição. Com o aceite, produzir o Short vertical e entregá-lo localmente. O envio do Short ao YouTube segue o pedido explícito do usuário.

Para revisar antes de enviar, peça uma entrega local. Edições passadas, revisões e renders manuais ficam locais. A automação é acionada por edição concluída e o próprio YouTube cuida da publicação no horário programado.

Os textos públicos são preparados em inglês. A descrição inclui pregador, igreja, título original da pregação, data em que foi pregada e link da fonte.

## Início rápido

Execute na raiz em PowerShell. Use uma pasta por pregação. Para uma fonte local, coloque o arquivo em `midia/tema/source.mp4`. Para SermonAudio, acrescente `--url` e o link da pregação ao primeiro `retomar`.

```powershell
./scr/editor.ps1 tema retomar
./scr/editor.ps1 tema ler 0 1200
# Após a seleção editorial e a criação de midia/tema/plano.txt
./scr/editor.ps1 tema plano
./scr/editor.ps1 tema retomar --nome Nome-Ingles
```

A automação salva o progresso, preserva os MP4 existentes e reutiliza os capítulos compatíveis. O modelo integrado gera 1080p para fontes 16:9 SDR de 1080p ou superiores e 720p para as demais fontes compatíveis, preservando a taxa de 30 ou 29,97 fps constantes da fonte. Outras fontes precisam de montagem adequada à sua taxa de quadros.

[Instalação e manual do fluxo](docs/fluxo.md) · [Guia de estilo](docs/guia-de-estilo.md) · [Modelos de capa](thumbnails/README.md) · [Plano de exemplo](midia/hallowed-be-thy-name/plano.txt)

## Estrutura

| Caminho | Conteúdo |
| --- | --- |
| `AGENTS.md` | Instruções para agentes de edição |
| `skills/` | Skills reutilizáveis |
| `docs/` | Manual de produção, guia de estilo e histórico |
| `scr/` | Editor, importação, catálogo, gráficos, capas e integração YouTube |
| `scr/receitas/` | Scripts históricos por pregação |
| `tests/` | Testes de unidade e integração |
| `thumbnails/` | Modelos, referências e guia de capas |
| `motion graphics/` | Catálogo de referências, fontes e licenças |
| `referencias-visuais/` | Ilustrações criadas para o projeto e painel de referências |
| `edicao/`, `english/`, `entrega/` | Materiais da primeira edição |
| `midia/` | Mídia de origem, elementos e materiais por pregação |
| `exports/` | MP4 final e thumbnail prontos para upload |

## Exportação e validação

O padrão é MP4 H.264 High Profile progressivo, YUV 4:2:0, 16:9, Rec. 709 para SDR, AAC-LC estéreo a 48 kHz e Fast Start. Preserve a taxa de quadros da fonte e escolha o bitrate conforme a resolução. [Recomendações do YouTube](https://support.google.com/youtube/answer/1722171).

Verifique duração, sincronia, decodificação integral, níveis de áudio, legibilidade dos versículos e créditos. Para thumbnails, use JPEG de 1920 × 1080 e avalie a chamada a 160 × 90.

## Repositório e arquivos de produção

O Git contém código, documentação, skills, templates, ilustrações produzidas para o projeto e catálogos. Os vídeos originais, renders, transcrições integrais, projetos binários, referência visual de terceiros e demais arquivos locais ignorados ficam na instalação de produção. As galerias podem ter prévias indisponíveis em um clone até que os arquivos de origem sejam recuperados pelo catálogo correspondente. Os materiais de terceiros conservam suas próprias condições de uso.

[Histórico de versões](docs/CHANGELOG.md) · [GitHub](https://github.com/ppgalindof/editor-ia).
