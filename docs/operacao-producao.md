# Operação local do Editor IA v0.6.4

O Python coordena a fila, dependências, transcrição, alinhamento de tempos, relatórios e YouTube. O Codex decide a montagem e opera o Resolve pelo MCP. O worker espera processos e serviços localmente, com logs e checkpoints.

O worker valida a duração da seleção, as âncoras e a disposição dos cartões antes de montar. Se a validação falhar no modo Codex, envia o erro concreto para uma correção editorial delimitada. Produções completas geram uma capa com candidatos de frames reais da gravação e um Short vertical de até 60 segundos em `shorts/`. Com publicação habilitada, os dois vídeos são agendados juntos.

## Iniciar pelo executável

Abra `EditorIA.exe` na raiz do repositório, selecione o MP4 ou cole o link oficial da pregação no SermonAudio e clique em **Iniciar produção**. O Python obtém o vídeo por link quando disponível. Um vídeo local inicia a edição com os créditos em branco. Se o agendamento estiver habilitado, o aplicativo pede título original, pregador, igreja, data e link da fonte ao chegar à publicação. Os créditos também podem ser fornecidos antes, como JSON opcional nas opções avançadas. A opção de publicar depende da decisão editorial aprovada. O padrão de programação do vídeo principal continua às 18h de Brasília na primeira data livre.

Para iniciar a edição local de um arquivo pelo executável sem abrir a interface, execute na raiz:

```powershell
& .\EditorIA.exe --start-file 'target\pregacao.mp4' --name 'Example-Sermon' --report '.local\inicio.json' | Out-Null
Get-Content -Encoding utf8 '.local\inicio.json'
```

O diretório do relatório deve existir. O relatório informa o ID do job, o PID e o log do worker ou o erro de inicialização. O Python executa a edição principal e o Short em segundo plano, usa a configuração local e aciona o Codex nas decisões editoriais. Para agendar os dois vídeos no canal vinculado, acrescente `--publish --credits caminho\creditos.json`. Consulte o job e os links confirmados com `./scr/pipeline.ps1 status --job <id>`.

Quando o Resolve Studio está fechado, o worker o inicia com `-nogui` e aguarda a API de scripting local. A montagem cria o projeto e importa a gravação automaticamente. No painel, a conversão da fonte pelo FFmpeg aparece antes da montagem e do render. Depois da aprovação editorial, o Python inicia a exportação pela API local do Resolve a partir da mesma timeline, dispensando outra chamada ao Codex.

O executável abre a fila sem exigir terminal. Mostra a etapa atual e o erro ou decisão pendente. Use **Retomar job** após resolver a pendência, **Cancelar** para interromper o processo próprio, **Abrir pendências** para os contratos de decisão e **Abrir mídia** para os insumos. O executável deve permanecer na raiz do projeto, pois aciona os scripts e o ambiente Python local. Se a janela for fechada durante a execução, o worker local pode continuar e o estado fica disponível na próxima abertura.

O painel de acompanhamento identifica **Python local** durante as operações executadas pelo worker e **Codex** somente enquanto houver uma chamada editorial da CLI em andamento. O log registra horário, início e término das etapas e duração, além dos tokens informados por chamada. O total distingue entrada nova + saída e entrada em cache. Chamadas em andamento ou sem telemetria aparecem explicitamente. Selecione um job anterior para consultar seu histórico sem reiniciar a produção.

Use **Minimizar para a bandeja** para ocultar a janela mantendo o acompanhamento. Passe o mouse sobre o ícone do Editor IA para ver a etapa e o percentual geral do job selecionado. Cada etapa tem o mesmo peso na barra, e o progresso informado pelo Resolve durante o render final conta como fração da etapa. Abra a janela pelo ícone ou pelo menu da bandeja.

Se uma etapa falhar ou atingir o tempo limite, o worker consulta o Codex sobre a interrupção. Quando o Resolve publica progresso e o percentual fica parado, `render_stall_seconds` define quanto tempo o worker espera antes do diagnóstico (padrão 300 segundos). O Codex devolve uma decisão para a etapa afetada. O Python retoma a execução pelos checkpoints existentes. Se a revisão já forneceu um ajuste, o Python pode aplicá-lo diretamente pela API do Resolve para gerar uma prévia extra, que passa pela avaliação editorial antes da exportação. Se a falha exigir intervenção, o painel mostra o diagnóstico. Uma falha de publicação vai para conferência no Studio. Cancelamentos e esperas previstas, como preencher créditos ou fornecer uma decisão no modo manual, seguem o fluxo próprio.

O aplicativo localiza diretamente o Python do projeto `../transcritor` ou o executável indicado em `EDITOR_PYTHON`. Acrescenta ao ambiente os caminhos locais do FFmpeg e Codex. A geração de capa usa PowerShell 7 quando disponível ou o Windows PowerShell instalado com o sistema. Para identificar uma dependência ausente, o erro indica o nome do executável.

Para novas produções, `render_backend: "resolve_mcp"` e `resolve_editorial: true` são os padrões. Mantenha o DaVinci Resolve Studio instalado, com o servidor `ResolveMCP.exe` e acesso à API local. Se o Resolve estiver no gerenciador de projetos e a API ainda não estiver pronta, abra um projeto vazio e retome. Jobs gravados anteriormente mantêm a configuração original. `render_backend: "ffmpeg"` permite executar as receitas anteriores quando solicitado.

O worker abre o Resolve localmente quando necessário e acompanha a disponibilidade da API por até `resolve_startup_timeout_seconds` (300 por padrão). Só inicia o Codex MCP depois de confirmar essa conexão. O painel identifica esse intervalo como espera local. Se o aplicativo encerrar durante a abertura ou a API permanecer indisponível, abra o Resolve, confira a mensagem exibida e retome o mesmo job.

O nível da trilha definido no plano do Codex é aplicado tecnicamente ao WAV auxiliar pelo worker, com ganho fixo e conferência do pico, antes da importação. A faixa continua independente na timeline, enquanto o Resolve faz a normalização da voz. O WAV original permanece preservado.

### Controle editorial da timeline

1. O Codex escolhe os trechos, as cenas e os elementos visuais. O Python resolve as âncoras verbais e prepara o manifesto com frames, mídias autorizadas e horários das falas.
2. A fase `timeline` envia ao Codex os trechos, contatos de frames de origem e arte e detalhes de cada cartão. O contrato define zoom e foco da câmera, crop e escala das ilustrações, animação, largura da composição, posição/tamanho/contraste de texto, fades, níveis de áudio e encerramento. A ordem e a quantidade de elementos devem coincidir com o plano alinhado.
3. O Codex usa o MCP para criar um projeto Resolve próprio, inserir a timeline e aplicar o plano em composições Fusion por corte, com checkpoint após cada operação. Uma prévia de 960 × 540 (540 × 960 no vertical) é renderizada localmente. O worker aguarda, verifica o MP4 e prepara amostras em pontos do início, meio, fim, ilustrações e textos.
4. Em `timeline-review-r2-01`, o Codex inspeciona as amostras e a validação técnica da prévia. `adjust` retorna o plano completo corrigido; a montagem é refeita em outro projeto e submetida a uma nova avaliação. `targeted_revision` encaminha cortes e narrativa do vídeo principal ao fluxo de correção editorial em nova versão, antes do render final. `approved` confirma exatamente o plano mostrado. `human_review` ou o limite de `max_auto_revisions` suspende o job para o operador. O limite também se aplica à revisão editorial da exportação final.
5. O MCP abre o mesmo projeto e timeline aprovados, salva DRT/DRP e inicia o render H.264 na resolução final. O Python acompanha o Resolve e valida o MP4. A revisão da publicação continua após a exportação.

Os contratos e contatos ficam em `.local/pipeline/jobs/<id>/timeline/` e `timeline-review-*/`. A pasta `resolve/` guarda manifestos, checkpoints de montagem, prévias, recibos e aprovação. Os Shorts usam pastas equivalentes prefixadas por `short-`. As prévias podem exigir renderização adicional, e o Codex participa das decisões e chamadas MCP. O modelo avalia amostras estáticas e métricas do áudio; o fluxo automatizado ainda precisa de conferência de movimento e escuta direta quando necessárias. Evite alterar o projeto Resolve durante a avaliação para que a exportação corresponda à timeline revisada.

A composição `r2` garante opacidade zero antes e depois dos intervalos de cada gráfico, testando esses valores na própria API do Fusion antes de renderizar. O eixo horizontal do contrato indica o centro da coluna de texto. Na retomada de uma prévia antiga, a montagem corrigida usa um projeto novo e uma decisão independente, preservando o plano e o vídeo de diagnóstico.

Na validação de 0.6.0, a fixture sintética de dois cortes e uma ilustração foi montada pelo Codex CLI via MCP, com retomada a partir do checkpoint do primeiro corte. Uma decisão controlada de aprovação permitiu renderizar o mesmo projeto em 960 × 540 e 1280 × 720. Ambos os MP4 de seis segundos passaram na decodificação integral e nos perfis H.264 High, Rec.709, 30 fps, AAC estéreo e Fast Start. Em testes separados, respostas reais do Codex passaram pelos contratos de plano e revisão de prévia; a revisão retornou `adjust`. A suíte de 45 testes passou nos ambientes de edição e YouTube. A qualidade editorial de uma pregação completa ainda precisa ser medida em produção.

O Short usa a transcrição compartilhada, enquadramento vertical e uma frase introdutória animada. A montagem nativa passa pela decisão de foco do Codex e pela revisão da prévia vertical. Reenquadramentos variáveis e montagens ilustradas mais complexas seguem a skill `shorts`. Jobs novos com publicação habilitada agendam o Short no mesmo horário do principal. Jobs criados sob a regra anterior mantêm a configuração gravada.

Para reconstruir a interface, execute `./scr/build-launcher.ps1`. Requer PyInstaller e Tkinter no Python existente. O binário e os arquivos intermediários de build ficam locais e não entram no Git.

## Usar o terminal ou um worker independente

Na raiz, use o mesmo ambiente Python do editor. O arquivo `.local/pipeline-config.json` pode ser criado a partir de `config/pipeline.example.json`. Defina `editorial_mode` como `codex` para invocação editorial não interativa com a autenticação legítima instalada, ou `manual` para gerar e receber JSON sem invocar outro modelo. O modo manual é o padrão do exemplo, e o modo Codex pode combinar arte e metadados em uma única invocação com `combine_direction_metadata`. Configure modelos e esforço por fase em `model_by_phase` e `reasoning_by_phase` se necessário. O orçamento auxiliar interrompe novas chamadas ao atingir o limite e pede decisão manual. Os modelos não participam de espera local de render ou upload.

```powershell
# Preferencialmente use a configuração local em modo codex.
./scr/pipeline.ps1 enqueue --job exemplo --name Example-Sermon --url 'https://www.sermonaudio.com/sermons/123456' --config .local/pipeline-config.json --no-publish
./scr/pipeline.ps1 run --job exemplo
./scr/pipeline.ps1 start --job exemplo  # Inicia ou retoma em segundo plano e retorna imediatamente.
./scr/pipeline.ps1 status --job exemplo
./scr/pipeline.ps1 resume --job exemplo
./scr/pipeline.ps1 cancel --job exemplo
./scr/pipeline.ps1 validate --job exemplo

# Arquivo local. Os créditos podem ser preenchidos depois da edição.
./scr/pipeline.ps1 enqueue --job exemplo-local --name Example-Local --file 'C:\Videos\sermon.mp4' --config .local/pipeline-config.json --no-publish

# Um worker sequencial, adequado à GPU local.
./scr/pipeline.ps1 worker --max-workers 1

# Consulta e simulação: nenhum download, render ou upload é iniciado pelo dry-run.
./scr/pipeline.ps1 run --job exemplo --dry-run
```

`--publish` habilita a etapa do YouTube para um job novo autorizado. O publicador usa os créditos oficiais em `midia/<job>/creditos.json` e exige `review.local.json` com `decision: approved`. A atualização tardia dos créditos de um vídeo local permite retomar a publicação sem repetir a transcrição ou renderização. O publicador valida o pacote e reconcilia uploads privados, capas e horários já registrados. Não utilize jobs de teste ou reuso de uma edição anterior para publicação.

O estado em `.local/pipeline/jobs/<id>/state.json` é atualizado atomicamente. No Windows, um leitor ou antivírus pode bloquear temporariamente a substituição; a versão 0.6.1 repete essa operação com uma pequena espera. Se o bloqueio persistir, os arquivos `state.json` e `state.working.json` preservam os checkpoints anterior e candidato. Um lock do worker protege as operações da GPU e o publicador mantém seu lock próprio. Cada etapa persiste hashes de artefatos, versão de código, tempo, tentativas e erros. Um cancelamento preserva checkpoints e encerra a árvore de subprocessos própria. `resume` reutiliza os resultados íntegros. Se um plano já renderizado mudar, use novo ID/nome para preservar o MP4 anterior. O cache de capítulos do renderizador continua válido quando suas entradas e configuração coincidem. O worker em lote percorre jobs na fila ou em retomada, sem invocar o modelo para status.

## Contratos editoriais e pendências

As fases de seleção, direção, metadados e revisão têm schemas versionados em `config/schemas/`. No modo combinado a direção retorna também a proposta de metadados. O Codex recebe apenas as skills necessárias à decisão e o pacote pertinente. Os prompts são preparados localmente em `.local/pipeline/jobs/<id>/<fase>/*.prompt.txt`. A CLI usa stdin e schema estruturado, com sandbox de leitura, área de trabalho isolada e sem aprovação automática de comandos de shell. O conteúdo do pacote é tratado como dado. A etapa registra métricas quando os eventos fornecem uso real. A leitura compacta integral contém blocos b000, b001 etc. O alinhador resolve âncoras em tempos de gravação; correspondência aproximada é restrita à janela e exige confiança e unicidade. O plano atual continua em `plano.txt`.

Uma revisão `targeted_revision` aciona automaticamente até `max_auto_revisions` correções (padrão 1) usando somente o trecho selecionado, a decisão anterior e os problemas identificados. Cada rodada tem um orçamento próprio de `max_revision_auxiliary_tokens` (padrão 220.000), compartilhado entre a preparação da correção e as chamadas editoriais da nova versão, incluindo a revisão final. O consumo da versão original fica no orçamento `max_auxiliary_tokens`. Uma produção bloqueada por falta de orçamento durante a preparação pode ser retomada pelo app e usar a reserva. A nova versão reutiliza a transcrição e preserva a edição anterior. O app acompanha o job associado e indica o consumo das versões anteriores. A intervenção humana continua disponível se a correção não for validada, se o orçamento da rodada ou o limite de revisões for atingido ou se a revisão pedir avaliação humana.

Quando o SermonAudio exigir um navegador, o Python abre o Microsoft Edge em um perfil dedicado e procura os dados e o botão Download da página pública. Se o site pedir verificação, complete-a na janela do Edge. O worker tenta prosseguir por até dois minutos. Em uma instalação nova, configure o navegador auxiliar com `./scr/instalar-navegador.ps1`. Se a página continuar indisponível, ainda é possível usar a captura de `midia/<id>/pagina.local.txt` conforme `docs/fluxo.md`. Se o catálogo não tiver arte adequada, selecione e registre o ativo autorizado e revise a decisão artística. O sistema não infere licença desconhecida.

## Acervo local

```powershell
./scr/pipeline.ps1 asset-search repentance
./scr/pipeline.ps1 asset-add midia/tema/obra.jpg --title 'Title' --author 'Author' --source-url 'https://example.org/art' --evidence-url 'https://example.org/license' --license 'Public domain' --tags 'faith, repentance' --approved
```

O SQLite local guarda autoria, proveniência, licença, evidência, SHA-256, dHash, orientação implícita pelas dimensões e histórico por job. A consulta recupera até cinco candidatos autorizados, deduplica por semelhança e considera reutilização. O worker prepara mosaicos e metadados enxutos. O cadastro requer verificação humana/editorial da licença. Os exemplos acima são ilustrativos e não autorizam um ativo real.

## Revisão, Shorts e registros

O relatório `midia/<id>/validacao.local.json` registra decodificação integral, perfil, duração, resolução, áudio, thumbnail e 8–16 amostras de revisão. A decisão `review.local.json` pode ser `approved`, `targeted_revision` ou `human_review`. A escuta direta, quando indisponível, é uma limitação explícita. Os eventos JSONL e métricas locais registram tempo e tokens por invocação CLI sem somar snapshots cumulativos. A contagem de respostas internas fica nula quando a interface não a fornece. Os custos financeiros ficam indisponíveis sem dados oficiais.

O comando `./scr/pipeline.ps1 derive-short --job <id>` usa o primeiro candidato válido de até 60 segundos dentro do vídeo principal e prepara MP4, capa, descrição e prévia locais. A edição principal e sua programação permanecem preservadas. Para cenas que exigem reenquadramento ou ilustrações verticais elaboradas, use os recursos da skill `shorts` e confirme a revisão antes de publicar.

Consulte [benchmark e lacunas](benchmark-v0.5.0.md) para os resultados medidos e os itens ainda pendentes.
