# Thumbnails Tomoteros

As capas históricas abaixo ilustram a composição. Para testar a leitura, reduza o JPEG final a 160 × 90.

| Modelo | Quando usar | Exemplo |
| --- | --- | --- |
| Pregador | O rosto e o gesto ajudam a transmitir a ideia do corte. Use um frame nítido da gravação. | Frame de *Why Pray Together?*, obtido da gravação |
| Cinematográfico | Uma cena ou metáfora ligada à passagem pode apresentar a pergunta central. Reserve as sombras para a chamada. | [What Did Moses See?](../../exemplos/thumbnails/02-cinematografico.jpg) |
| Histórico | O vídeo trata de um episódio, personagem ou contexto de época. Escolha uma obra licenciada ou uma ilustração adequada ao período. | [When the Church Prayed](../../exemplos/thumbnails/03-historico.jpg) |

Os três modelos exportam JPEG 1920 × 1080. O texto em marfim e dourado funciona sobre a base escura. O modelo de pregador usa Impact. Os outros usam Georgia. Use o vermelho profundo apenas como acento. Escolha de duas a cinco palavras em inglês e confira o resultado a 160 × 90.

Para novas capas, use exclusivamente um frame real do pregador ou fotografia ou obra de arte licenciada de acervo online. Os modelos históricos acima com imagens geradas por IA servem como referências de composição. Organize cada capa, imagem original e créditos em `thumbnails/<Nome>/`, mantendo uma cópia da capa final em `exports/`.

## Reutilizar no PowerShell

Execute na raiz deste projeto. `-Chamada` recebe as linhas na ordem de leitura. `-Contexto` aceita o nome do pregador ou a referência bíblica. Ajuste `-FocoX`, `-FocoY` e `-Zoom` para preservar olhos, gesto ou objeto em destaque.

```powershell
& ./scr/render-thumbnail.ps1 -Modelo pregador -Imagem thumbnails/jeffrey-homstad-frame.jpg -Chamada @('WHY PRAY','TOGETHER?') -Contexto 'JEFFREY HOMSTAD' -FocoX 0.49 -FocoY 0.10 -Zoom 1.27 -Saida thumbnails/teste-pregador.jpg
& ./scr/render-thumbnail.ps1 -Modelo historico -Imagem exemplos/thumbnails/Is-Good-Good-Enough/millais-original.jpg -Chamada @('GOOD','ENOUGH','FOR GOD?') -Contexto 'LUKE 18:9–14' -FocoX 0.5 -FocoY 0.07 -Zoom 1.05 -Saida thumbnails/teste-historico.jpg
```

## Fontes dos exemplos

- Retrato de Jeffrey Homstad extraído aos 16min42s de *Corporate Prayer*. [Gravação original no SermonAudio](https://www.sermonaudio.com/sermons/121726053525542).
- Moisés na fenda da rocha. Ilustração original gerada por IA para a edição *What Did Moses See?*.
- Igreja reunida em oração. Ilustração original gerada por IA para *Corporate Prayer*, usada como representação artística de Atos 1:14.

- [Is Good, Good Enough?](../../exemplos/thumbnails/Is-Good-Good-Enough/Is-Good-Good-Enough-thumbnail.jpg) usa gravura de 1864 de John Everett Millais e Dalziel Brothers, do Metropolitan Museum of Art, CC0. [Créditos da capa](../../exemplos/thumbnails/Is-Good-Good-Enough/fontes.md).
