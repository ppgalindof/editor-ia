---
name: thumbnails-tomoteros
description: Cria capas Tomoteros em inglês para pregações e temas bíblicos com os três modelos do canal.
---

# Thumbnail Tomoteros

Escolha uma chamada fiel de 2–5 palavras que complemente o título. Aspas só em fala literal. Compare com as últimas capas e varie a imagem. Use `./scr/editor.ps1 <id> acervo` para identificar possíveis repetições.

- `pregador` usa frame real e expressivo à direita, texto condensado à esquerda.
- `cinematografico` usa cena ou símbolo da passagem, com luz e sombra.
- `historico` usa arte de época verificada, serifa e moldura quente.

Gere a cena ou use imagem licenciada. Registre origem, autor e licença. Use um foco, carvão #101010, marfim #F2EBDD, dourado #C4A46B e vermelho #742D2D pontual. Reserve o canto inferior direito.

```powershell
./scr/render-thumbnail.ps1 -Modelo cinematografico -Imagem midia/tema/cena.png -Chamada @('What did','Moses see?') -Contexto 'JOHN 1:18' -Saida exports/Nome-thumbnail.jpg
```

Ajuste `-FocoX`, `-FocoY` e `-Zoom`. Verifique o JPEG 1920×1080 a 160×90. Combine o nome com o MP4. Guarde modelos e variações A/B em `thumbnails/` com nomes distintos. Consulte `thumbnails/README.md` para outros exemplos.
