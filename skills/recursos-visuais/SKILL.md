---
name: recursos-visuais
description: Seleciona ilustrações licenciadas e planeja motion graphics e versículos para o interior dos vídeos Tomoteros.
---

# Cenas e tipografia

- Parta dos trechos escolhidos. Agrupe buscas por tema e consulte primeiro `./scr/pipeline.ps1 asset-search TEMA`, que retorna até cinco ativos locais aprovados. Se faltar material adequado, pesquise em acervos licenciados e registre a fonte, licença e evidência com `asset-add` após conferência. Varie imagens entre vídeos com `./scr/editor.ps1 <id> acervo` e confira alertas. Consulte `docs/operacao-producao.md` para cadastro.
- Alterne a gravação e cenas ilustradas conforme a fala. O estilo aprovado em 19/12/2026 dissolve do pregador para a ilustração, anima a imagem com zoom subpixel suave e revela as palavras pronunciadas em motion graphics sobre a cena. Retorne ao pregador após a conclusão da ideia. Use `@` com `+imagem` nos trechos em que a ilustração e as palavras se reforçam.
- Na montagem Resolve pela API local de Python, use as composições Fusion vinculadas aos cortes para manter ilustrações, texto e curvas de animação editáveis. O Codex define o recorte, a intensidade e direção do movimento, a composição, a posição do texto e a duração das transições com base nos frames e nas obras aprovadas. O Python organiza tempos e ativos, monta a timeline e coordena automaticamente a revisão da prévia antes do render final.
- Para `+imagem`, use a imagem de origem ou um enquadramento com foco preservado no lado direito. Planeje as frases em inglês, curtas e sincronizadas por cláusula. O modelo reserva o lado esquerdo em sombras escuras para o texto em serifa marfim e dourado, e aplica a dissolução à imagem e ao texto juntos. Use esse estilo como preferência editorial nas futuras pregações e verifique a leitura e o movimento em uma prévia de vídeo.
- Nas âncoras dos cartões do pipeline, a primeira palavra da referência marca o instante de entrada da linha e deve ocorrer durante a cena. Palavras seguintes dentro do mesmo trecho podem desambiguar a ocorrência, sem prolongar a cena. Use expressões literais da transcrição.
- Use frames reais e a biblioteca de motion graphics. Gere imagens por IA apenas como último recurso para uma cena relevante sem material adequado. Para a capa siga exclusivamente $thumbnails-tomoteros, que exclui imagens geradas.
- Ilustre transições e preserve a leitura com luz quente, sombras azuladas, serifa marfim e dourado. Nas leituras bíblicas, revele por cláusulas as palavras pronunciadas e a referência em inglês. Confira a tradução e diferencie paráfrases e comentários. Sem legendas corridas salvo pedido.
- Salve os arquivos usados em `midia/<id>/`, registre atribuições, URL, autor, licença e eventual uso de IA nas notas e encaminhe créditos públicos obrigatórios para a descrição. Entregue nomes e tempos das cenas para `plano.txt`. Confira a prévia do render.
