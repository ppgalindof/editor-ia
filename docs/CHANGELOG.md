# Histórico de versões

## Correção da versão 0.5.0-rc1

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
