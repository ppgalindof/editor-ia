# Operação local do Editor IA v0.5.0

O Python coordena a fila, as dependências, a transcrição, a compilação do plano, a montagem, os relatórios e o YouTube. O Codex intervém apenas nas decisões editoriais. O worker espera processos e serviços localmente, com logs e checkpoints.

## Iniciar pelo executável

Abra `EditorIA.exe` na raiz do repositório (ou `EditorIA-Link.exe` se a versão anterior estiver aberta), selecione o MP4 ou cole o link oficial da pregação no SermonAudio e clique em **Iniciar produção**. O Python obtém o vídeo por link quando disponível. Um vídeo local inicia a edição com os créditos em branco. Se o agendamento estiver habilitado, o aplicativo pede título original, pregador, igreja, data e link da fonte ao chegar à publicação. Os créditos também podem ser fornecidos antes, como JSON opcional nas opções avançadas. A opção de publicar depende dos direitos de uso documentados e da decisão editorial aprovada. O padrão de programação do vídeo principal continua às 18h de Brasília na primeira data livre.

O executável abre a fila sem exigir terminal. Mostra a etapa atual e o erro ou decisão pendente. Use **Retomar job** após resolver a pendência, **Cancelar** para interromper o processo próprio, **Abrir pendências** para os contratos de decisão e **Abrir mídia** para os insumos. O executável deve permanecer na raiz do projeto, pois aciona os scripts e o ambiente Python local. Se a janela for fechada durante a execução, o worker local pode continuar e o estado fica disponível na próxima abertura.

O painel de acompanhamento identifica **Python local** durante as operações executadas pelo worker e **Codex** somente enquanto houver uma chamada editorial da CLI em andamento. O log registra horário, início e término das etapas e duração, além dos tokens informados por chamada. O total distingue entrada nova + saída e entrada em cache. Chamadas em andamento ou sem telemetria aparecem explicitamente. Selecione um job anterior para consultar seu histórico sem reiniciar a produção.

O aplicativo localiza diretamente o Python do projeto `../transcritor` ou o executável indicado em `EDITOR_PYTHON`. Acrescenta ao ambiente os caminhos locais do FFmpeg e Codex. A geração de capa usa PowerShell 7 quando disponível ou o Windows PowerShell instalado com o sistema. Para identificar uma dependência ausente, o erro indica o nome do executável.

Após um agendamento confirmado, o executável oferece a criação de um Short local. O candidato inicial usa a transcrição compartilhada, enquadramento vertical e uma frase introdutória animada. A revisão do enquadramento permanece necessária, especialmente quando o pregador se desloca, e montagens ilustradas mais complexas seguem a skill `shorts`. Envio do Short exige pedido separado.

Para reconstruir a interface, execute `./scr/build-launcher.ps1`. Requer PyInstaller e Tkinter no Python existente. O binário e os arquivos intermediários de build ficam locais e não entram no Git.

## Usar o terminal ou um worker independente

Na raiz, use o mesmo ambiente Python do editor. O arquivo `.local/pipeline-config.json` pode ser criado a partir de `config/pipeline.example.json`. Defina `editorial_mode` como `codex` para invocação editorial não interativa com a autenticação legítima instalada, ou `manual` para gerar e receber JSON sem invocar outro modelo. O modo manual é o padrão do exemplo, e o modo Codex pode combinar arte e metadados em uma única invocação com `combine_direction_metadata`. Configure modelos e esforço por fase em `model_by_phase` e `reasoning_by_phase` se necessário. O orçamento auxiliar interrompe novas chamadas ao atingir o limite e pede decisão manual. Os modelos não participam de espera local de render ou upload.

```powershell
# Preferencialmente use a configuração local em modo codex.
./scr/pipeline.ps1 enqueue --job exemplo --name Example-Sermon --url 'https://www.sermonaudio.com/sermons/123456' --config .local/pipeline-config.json --no-publish
./scr/pipeline.ps1 run --job exemplo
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

`--publish` habilita a etapa do YouTube para um job novo autorizado. Antes de publicar, complete `midia/<job>/creditos.json` com os dados oficiais e confirme `direitos.local.json` com `approved: true` e evidência verificável dos direitos e `review.local.json` com `decision: approved`. A atualização tardia dos créditos de um vídeo local permite retomar a publicação sem repetir a transcrição ou renderização. O publicador valida pacote, preserva upload privado, capa, agenda e reconciliação já existentes. O campo de evidência do executável registra a comprovação fornecida pelo operador. Não utilize jobs de teste ou reuso de uma edição anterior para publicação.

O estado em `.local/pipeline/jobs/<id>/state.json` é atualizado atomicamente. Um lock do worker protege as operações da GPU e o publicador mantém seu lock próprio. Cada etapa persiste hashes de artefatos, versão de código, tempo, tentativas e erros. Um cancelamento preserva checkpoints e encerra a árvore de subprocessos própria. `resume` reutiliza os resultados íntegros. Se um plano já renderizado mudar, use novo ID/nome para preservar o MP4 anterior. O cache de capítulos do renderizador continua válido quando suas entradas e configuração coincidem. O worker em lote percorre jobs na fila ou em retomada, sem invocar o modelo para status.

## Contratos editoriais e pendências

As fases de seleção, direção, metadados e revisão têm schemas versionados em `config/schemas/`. No modo combinado a direção retorna também a proposta de metadados. Os prompts são preparados localmente em `.local/pipeline/jobs/<id>/<fase>/*.prompt.txt`. A CLI usa stdin e schema estruturado, com sandbox de leitura, área de trabalho isolada e sem aprovação automática de comandos. O conteúdo do pacote é tratado como dado. A etapa registra métricas quando os eventos fornecem uso real. Se houver erro da CLI, ambiguidade de âncora ou decisão pendente, preencha o JSON da fase correspondente e retome o job. A leitura compacta integral contém blocos b000, b001 etc. O alinhador resolve âncoras em tempos de gravação; correspondência aproximada é restrita à janela e exige confiança e unicidade. O plano atual continua em `plano.txt`.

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
