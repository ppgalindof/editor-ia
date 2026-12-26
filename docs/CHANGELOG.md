# Histórico de versões

## Orçamento editorial opcional

- O teto local de tokens fica desativado por padrão para a produção e para as correções. A medição de consumo, os tempos limite e a aprovação antes da publicação continuam ativos.

## Render direto e revisão da entrega

- Em novos jobs, o Python monta e exporta o plano do Codex pela API local do Resolve. O vídeo principal e o Short passam por uma revisão editorial conjunta dos arquivos finais antes do agendamento. As prévias intermediárias ficam disponíveis por configuração.
- A validação técnica pode ser reutilizada enquanto o arquivo exportado e os dados da timeline mantiverem a mesma impressão digital.

## Diagnóstico de interrupções do pipeline — 2026-12-25

- O worker chama o Codex para diagnosticar falhas e renderizações sem avanço. Um ajuste visual já proposto pela revisão pode receber uma prévia extra. Falhas de envio ficam pendentes para conferência no YouTube Studio.

## Agendamento conjunto do Short — 2026-12-25

- Nas novas produções com publicação habilitada, o vídeo principal e o Short são agendados na mesma data e hora. O resultado registra os dois links confirmados. Os arquivos intermediários do Short ficam na pasta de trabalho do job.

## Correção do fluxo de revisão — 2026-12-25

- Quando a revisão editorial pede uma correção pontual, o Codex recebe uma reserva configurável de 220 mil tokens por rodada. A preparação da correção e a revisão da nova versão compartilham essa reserva, separada do orçamento da edição original.
- Jobs bloqueados por falta de orçamento na preparação da correção podem usar a reserva ao serem retomados no Editor IA. A aprovação editorial da versão final continua sendo exigida para agendar o vídeo principal.

## Validação do executável — 2026-12-23

- O painel mantém a atualização após erros transitórios de leitura e mostra o percentual real de renderização informado pelo Resolve.
- Fontes SDR com áudio em outras proporções ou taxas de quadros recebem uma cópia compatível com a montagem Resolve, preservando a gravação e a transcrição.
- Limita as margens dos cortes às pausas entre palavras, ajusta cartões à área disponível e aceita a união de trechos consecutivos sobrepostos sem alterar a ordem editorial.
- O painel acompanha uma revisão em andamento inclusive após ser reaberto e apresenta o motivo da pendência editorial. A normalização remove barras pretas embutidas quando três amostras confirmam uma área ativa próxima de 16:9.
- Validação real iniciada pelo executável: 12 de 12 etapas concluídas, MP4 de 4min17s em 720p validado, capa e agendamento confirmados pelo YouTube. Duas revisões editoriais exigiram novas prévias; o consumo acumulado foi de 433.479 tokens novos e de saída em 17 chamadas CLI. A suíte local registrou 45 testes aprovados e 16 ignorados.
- O compilador encerra cartões antes do seguinte no mesmo corte, preserva as âncoras das linhas e torna explícita a falta de tempo para exibição. A revisão amostra os dois lados das trocas consecutivas, e uma nova versão pode reutilizar a cópia normalizada da gravação idêntica.

## 0.6.4 — 2026-12-20

- Corrige a chave implícita de opacidade do Fusion que fazia cartões futuros aparecerem desde o primeiro frame. Verifica a invisibilidade fora do intervalo antes de iniciar a prévia.
- Centraliza as colunas de texto nas coordenadas escolhidas pelo Codex e limita a composição ao espaço disponível, incluindo o painel de texto das ilustrações.
- Uma implementação de composição corrigida gera novas prévias sem reutilizar a decisão da versão defeituosa. A revisão prévia pode encaminhar correções de seleção ao fluxo de revisão editorial automática, preservando a qualidade e a versão anterior.

## 0.6.3 — 2026-12-20

- O alinhador de cartões usa o contexto posterior de uma âncora dentro do mesmo trecho quando sua primeira palavra ocorre durante a exibição. Preserva os limites da cena e continua rejeitando referências externas ou ambíguas.

## 0.6.2 — 2026-12-20

- A inicialização do DaVinci Resolve passa a ser aguardada pelo worker local por até cinco minutos antes de qualquer chamada MCP. Evita o timeout fixo de 60 segundos do lançamento pelo MCP e o consumo de tokens enquanto o aplicativo está carregando. O painel informa a espera local; erros da ferramenta são preservados na mensagem da pendência.
- A trilha recebe o nível LUFS escolhido pelo Codex antes de ser importada pelo Resolve, mantendo o envelope musical e a faixa editável. Remove a dependência da normalização nativa da trilha, que rejeitava determinados níveis.

## 0.6.1 — 2026-12-20

- Corrige bloqueios transitórios do Windows durante a gravação atômica dos checkpoints e créditos. O worker repete a substituição do arquivo, preservando o estado anterior e o temporário se o acesso continuar negado.

## 0.6.0 — 2026-12-20

- Plano editorial nativo por corte, cartão e ilustração: Codex decide foco, zoom, composição, tipografia, duração das transições, níveis de voz/trilha e fade final. O worker alinha os tempos e o Resolve aplica as decisões por MCP.
- Montagem por corte com checkpoints, prévias locais, avaliação editorial das amostras e nova montagem quando o plano precisa de ajuste. O render final parte do projeto efetivamente aprovado, com DRT/DRP editáveis.
- Contratos `timeline` e `timeline_review`, histórico de chamadas e limite de revisões. O aplicativo 0.6.0 acompanha essas fases também no Short automático. Jobs anteriores mantêm seus checkpoints.
- O teto auxiliar de exemplo passa a 220 mil tokens por job, considerando as novas chamadas de montagem e revisão. O valor continua configurável.

## Correção da versão 0.5.0-rc1

- Backend de novas produções com DaVinci Resolve Studio via Codex MCP, projeto/timeline nativos e monitoramento local do render. O worker usa skills pertinentes nas decisões e tenta uma revisão localizada em nova versão antes de solicitar intervenção humana.
- A geração da thumbnail ajusta o texto secundário à largura disponível e omite contextos longos demais, evitando interromper a fila por uma linha opcional.
- Painel do aplicativo com histórico resumido em tempo real, identificação de Python local e Codex, duração por etapa e consumo de tokens reportado pela CLI.
- O MP4 local inicia a edição sem créditos. O aplicativo solicita os dados oficiais somente na etapa de publicação e permite retomar usando a edição já renderizada.
- Entrada principal simplificada por link do SermonAudio, com leitura automática da página pública, download oficial e fallback para Microsoft Edge em caso de exigência de navegador. A interface exibe o estado da fila em português.
- O aplicativo Windows inicia o orquestrador pelo Python local, sem depender do PowerShell 7 no PATH do desktop. A capa usa o PowerShell disponível e a publicação usa diretamente o Python isolado do YouTube.
- Autoteste do executável verifica a inicialização do pipeline e localiza as ferramentas locais.

## 0.5.0-rc1 — 2026-12-19

- Orquestrador Python com fila persistente, etapas locais, contratos editoriais, acervo SQLite, QA e métricas; interface Windows EditorIA.exe para iniciar por link ou arquivo.
- Publicação com gate de autorização dos direitos e aprovação editorial; transcrição compartilhada e modo combinado de direção/metadados no Codex CLI.
- Oferta de Short de até 60 segundos após a programação confirmada de uma pregação principal, com skill de edição vertical e renderização/validação local em 1080×1920.

## 0.4.0 — 2026-12-19

- Zoom de ilustrações por interpolação subpixel com transição de velocidade suave, preservando 30 ou 29,97 fps.
- Estilo aprovado de cena ilustrada `+imagem`, com fundo escuro, texto em marfim e dourado revelado no ritmo da fala, e dissolução conjunta da arte e da tipografia.
- Skills e guia visual atualizados para aplicar esse estilo nas futuras edições.
- Render e timeline XML em 1080p para fontes compatíveis de alta resolução, mantendo 720p para fontes de resolução inferior.
- Confirmação do agendamento com novas consultas por até 15 segundos se a atualização da API ainda não estiver visível, sem repetir o upload ou a alteração de status.

## 0.3.0 — 2026-12-18

- Cinco skills com coordenação do fluxo completo e atalhos para tarefas isoladas.
- YouTube Data API v3 com OAuth local, prévia de metadados, envio privado, capa e confirmação do agendamento na primeira data livre às 18h de Brasília, incluindo fins de semana.
- Registro por canal e hash do vídeo para retomar falhas sem repetir uploads confirmados.
- Montagem e XML a 29,97 fps, prioridade a acervos online e capas com imagens reais do pregador ou de fontes licenciadas.

## 0.2.0 — 2026-12-18

- Instruções e skills compactas, com referências consultadas sob demanda.
- Scripts em `scr/`, receitas históricas em `scr/receitas/`, documentação em `docs/` e testes em `tests/`.
- Download do SermonAudio, créditos, retomada por etapas e verificação da mídia.
- Leitura compacta do JSONL, busca por frase e SRT opcional.
- Cartões animados de versículo, destaque e rodapé com tempos automáticos ou manuais. Catálogo local por conteúdo e semelhança visual.
- Montagem 720p30 com cache de capítulos, cópia de vídeo compatível, recodificação de contingência, XML, prévias e validação integral.
- Plano e materiais compartilháveis de Hallowed Be Thy Name.

## 0.1.0 — 2026-12-18

- Primeira versão do fluxo editorial Tomoteros, com documentação e duas skills versionadas.
- Receitas de edição para What Did Moses See? e Why the Church Prays Together.
- Renderizador de thumbnails com três famílias visuais e guia de estilo.
- Catálogos de referências, fontes e ilustrações do projeto.
- Configuração Git para versionar o projeto e preservar localmente os arquivos de produção.
