---
name: thumbnails-tomoteros
description: Cria thumbnails em inglês para o canal cristão Tomoteros usando o rosto real do pregador ou uma imagem ligada ao texto da mensagem. Use para cortes de pregações, ensaios bíblicos, apologética e história da igreja.
---

# Thumbnails Tomoteros

Comece pelo tema do corte, pelo trecho falado ou pela passagem bíblica. Escolha uma chamada verdadeira, geralmente de duas a cinco palavras em inglês, que complemente o título do vídeo. Trate aspas como citação literal. Quando usar um retrato, extraia da própria gravação um frame em que rosto, olhar e gesto estejam nítidos.

Escolha a família que melhor comunica a ideia.

- **Pregador**. Retrato real em destaque à direita, fundo carvão e chamada condensada à esquerda em marfim e dourado. Use quando o rosto e seu gesto ajudarem a apresentar a mensagem.
- **Cinematográfico**. Cena bíblica ou símbolo específico do que foi dito. Separe o foco e a tipografia pelo contraste entre luz e sombra. A imagem pode ser original, gerada para o vídeo ou obtida de uma fonte com licença de uso adequada.
- **Histórico**. Cena ou retrato de época, serifas e moldura em tons quentes. Verifique o período e a procedência da imagem. Inclua data somente quando servir ao tema.

Use preto #101010, marfim #F2EBDD, dourado #C4A46B e, quando fizer sentido, um pequeno acento em vermelho #742D2D. Mantenha um foco visual, texto grande e área livre para a duração no canto inferior direito. Use a arte do ZIP de referências como estudo de composição. Faça a capa com mídia adequada à publicação e registre a origem de imagens da internet.

Escolha uma imagem nova a cada vídeo sempre que possível. Use um frame da pregação ou, quando a mensagem pedir uma capa temática, procure uma imagem na internet com licença adequada ou gere uma ilustração específica para a passagem. Compare a capa com as recentes e preserve a continuidade visual pela tipografia, paleta e composição.

Os [modelos e comandos](../../thumbnails/README.md) acompanham o script `thumbnails/render-thumbnail.ps1` no projeto editor-ia. A partir desse projeto, execute o script com `-Modelo`, `-Imagem`, `-Chamada`, `-Contexto` e `-Saida`. Ajuste `-FocoX`, `-FocoY` e `-Zoom` pelo enquadramento. Se estiver em outro projeto, procure a pasta `thumbnails` do workspace e use os modelos de editor-ia como referência quando estiverem acessíveis.

Confira a legibilidade da chamada a 160 × 90. Exporte o JPEG em 1920 × 1080 e entregue o arquivo com a thumbnail ao lado do vídeo em `exports` quando fizer parte de uma edição. Para um pedido só de modelos ou variações, salve na pasta `thumbnails`. Use nomes distintos para variações de teste A/B.
