# Editor IA · Tomoteros

Aplicativo Windows para editar pregações em inglês. Recebe um arquivo local ou link do SermonAudio e prepara o vídeo principal, um Short de até 60 segundos, capas e metadados. O Python coordena a fila e a validação. O Codex toma as decisões editoriais e aplica a montagem no DaVinci Resolve Studio via MCP.

## Começar em outro computador

```powershell
git clone https://github.com/ppgalindof/editor-ia.git
cd editor-ia
```

Siga o [guia de instalação e migração](docs/instalacao.md) para configurar Python, FFmpeg, Codex e Resolve, gerar o `EditorIA.exe` ou executar a interface pelo Python. O mesmo guia explica como transportar os arquivos de produções em andamento.

Abra o aplicativo, informe a fonte e inicie a produção. Para entregar localmente, desmarque o agendamento. Com publicação habilitada e o canal vinculado, o vídeo principal e o Short são agendados juntos às 18h de Brasília, na primeira data livre a partir de amanhã, inclusive aos fins de semana. Revisões e tarefas isoladas são entregues localmente.

## Estrutura do clone

| Caminho | Conteúdo |
| --- | --- |
| `scr/` | Aplicativo, pipeline, edição, renderização e YouTube. `scr/receitas/` contém scripts históricos. |
| `config/` | Configuração de exemplo, contratos JSON e template de gráficos. |
| `docs/` | Instalação, operação, estilo, referências visuais e histórico. |
| `skills/` | Instruções reutilizáveis para as etapas de edição. |
| `tests/` | Testes de unidade e integração. |
| `exemplos/` | Planos, notas, créditos, capas e ilustrações de edições anteriores. |
| `AGENTS.md` | Fluxo que o Codex segue ao trabalhar neste repositório. |

O aplicativo cria as pastas de trabalho à medida que precisa delas. Os principais resultados ficam em `exports/`, `shorts/`, `thumbnails/` e `metadados/`. A mídia de cada job fica em `midia/` e os checkpoints em `.local/`. O Git ignora esses caminhos.

## Manuais

- [Operação de produção](docs/operacao-producao.md) para fila, terminal, pendências e retomada.
- [Editor de tarefas isoladas](docs/fluxo.md) para transcrição, planos, renderização e receitas históricas.
- [Guia de estilo](docs/guia-de-estilo.md) e [modelos de capa](docs/referencias/capas.md).
- [Canal e agendamento no YouTube](docs/youtube.md).
- [Histórico de versões](docs/CHANGELOG.md).
