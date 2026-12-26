---
name: thumbnails-tomoteros
description: Cria capas Tomoteros em inglês para pregações e temas bíblicos com os três modelos do canal.
---

# Thumbnail Tomoteros

Escolha uma chamada fiel de 2–5 palavras que complemente o título. Aspas só em fala literal. Use exclusivamente um frame real do próprio pregador ou uma fotografia ou obra de arte encontrada na internet com licença de publicação adequada. Não use imagens geradas por IA nas thumbnails, mesmo que tenham sido produzidas para o vídeo. Compare com as últimas capas e varie a imagem.

- `pregador` usa frame real e expressivo à direita, texto condensado à esquerda.
- `cinematografico` usa uma fotografia ou obra de acervo online que ilustre a passagem, com luz e sombra.
- `historico` usa arte de época de acervo online, serifa e moldura quente.

Prefira o rosto do pregador quando estiver nítido e expressivo. Caso contrário, pesquise nos acervos de museus, Wikimedia Commons ou bancos de fotografias licenciadas. Registre a URL, autor, licença ou timestamp da gravação em `thumbnails/<Nome>/fontes.md`. Use um foco, carvão #101010, marfim #F2EBDD, dourado #C4A46B e vermelho #742D2D pontual. Reserve o canto inferior direito.

```powershell
./scr/render-thumbnail.ps1 -Modelo historico -Imagem thumbnails/Is-Good-Good-Enough/millais-original.jpg -Chamada @('GOOD','ENOUGH','FOR GOD?') -Contexto 'LUKE 18:9–14' -Saida thumbnails/Is-Good-Good-Enough/Is-Good-Good-Enough-thumbnail.jpg
```

Ajuste `-FocoX`, `-FocoY` e `-Zoom`. Verifique o JPEG 1920×1080 a 160×90. Guarde a imagem de origem, a capa final e os créditos em `thumbnails/<Nome>/`, com nome correspondente ao MP4. Copie a capa final também para `exports/<Nome>-thumbnail.jpg` quando for uma edição de vídeo. Guarde variantes A/B com nomes distintos. Consulte `docs/referencias/capas.md`.

`-Contexto` é opcional e deve conter uma referência bíblica ou rótulo curto. O renderizador reduz a fonte dentro do limite de leitura e omite um contexto longo demais, permitindo concluir a capa com a chamada principal.
