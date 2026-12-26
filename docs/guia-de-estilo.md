# Guia de estilo Tomoteros

## Direção editorial

Conteúdo em inglês, com voz original do pregador e narrativa fiel ao contexto. Abertura com pergunta ou afirmação da própria pregação, desenvolvimento, clímax e aplicação. A preferência de duração é de 5 a 10 minutos.

## Identidade visual

| Elemento | Direção |
| --- | --- |
| Preto carvão | #101010 |
| Dourado envelhecido | #C4A46B |
| Branco marfim | #F2EBDD |
| Vermelho profundo | #742D2D (acento opcional) |
| Títulos e passagens | Georgia ou serifas de caráter editorial |
| Chamadas compactas | Impact, Bahnschrift ou sans-serif de alta legibilidade |

Use luz quente e sombras azuladas, contraste equilibrado, espaço de leitura e composição sóbria. Varie as imagens de acordo com o conteúdo da pregação. Priorize fotografias, obras, mapas e vídeos de acervos online com licença adequada à publicação. Faça buscas agrupadas por tema e registre autor, fonte e licença. Use imagens da própria gravação e motion graphics quando atenderem à narrativa. A geração de imagens por IA fica como último recurso para cenas relevantes sem material adequado.

## Motion graphics

Revele palavras e cláusulas no ritmo da fala. O estilo aprovado em 19/12/2026 entra por dissolução em uma ilustração em tela cheia, com o assunto à direita, sombras escuras à esquerda e texto em marfim e dourado que aparece por cláusula enquanto a voz continua. O texto e a imagem saem juntos por dissolução para retornar ao pregador. Use `@` com `+imagem` em cenas onde as próprias palavras ganham força com a ilustração. O zoom de 5,5% usa interpolação subpixel e aceleração e desaceleração suaves para evitar a vibração de recortes arredondados por quadro. Mostre a referência bíblica durante a leitura, confira a tradução, diferencie comentários do pregador e mantenha linhas curtas para leitura. Consulte [as fontes de motion graphics](referencias/motion-graphics/fontes.json) e [o painel visual](../exemplos/referencias-visuais/index.html).

## Thumbnail

Escolha entre retrato real do próprio pregador, fotografia licenciada ou obra de acervo online relacionada à pregação. Imagens geradas por IA ficam reservadas às ilustrações internas do vídeo. Use de duas a cinco palavras em inglês, uma ideia central e contraste suficiente para leitura a 160 × 90. Preserve o canto inferior direito para a duração. Guarde a capa e a imagem de origem em `thumbnails/<Nome>/`. [Modelos e renderizador](referencias/capas.md).

## Som e entrega

A voz deve permanecer em primeiro plano, com trilha instrumental original ou licenciada. Entregue MP4 progressivo H.264, áudio AAC-LC estéreo a 48 kHz, proporção 16:9 e cor Rec. 709 para SDR. Preserve a taxa de quadros e a resolução adequada à fonte.
