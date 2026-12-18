# Thumbnails Tomoteros

![Três modelos de thumbnail](previews.jpg)

| Modelo | Quando usar | Exemplo |
| --- | --- | --- |
| Pregador | O rosto e o gesto ajudam a transmitir a ideia do corte. Use um frame nítido da gravação. | [Why Pray Together?](01-pregador.jpg) |
| Cinematográfico | Uma cena ou metáfora ligada à passagem pode apresentar a pergunta central. Reserve as sombras para a chamada. | [What Did Moses See?](02-cinematografico.jpg) |
| Histórico | O vídeo trata de um episódio, personagem ou contexto de época. Escolha uma obra licenciada ou uma ilustração adequada ao período. | [When the Church Prayed](03-historico.jpg) |

Os três modelos exportam JPEG 1920 × 1080. O texto em marfim e dourado funciona sobre a base escura. O modelo de pregador usa Impact. Os outros usam Georgia. Use o vermelho profundo apenas como acento. Escolha de duas a cinco palavras em inglês e confira o resultado a [160 × 90](previews-160.jpg).

## Reutilizar no PowerShell

Execute na raiz deste projeto. `-Chamada` recebe as linhas na ordem de leitura. `-Contexto` aceita o nome do pregador ou a referência bíblica. Ajuste `-FocoX`, `-FocoY` e `-Zoom` para preservar olhos, gesto ou objeto em destaque.

```powershell
& ./thumbnails/render-thumbnail.ps1 -Modelo pregador -Imagem thumbnails/jeffrey-homstad-frame.jpg -Chamada @('WHY PRAY','TOGETHER?') -Contexto 'JEFFREY HOMSTAD' -FocoX 0.49 -FocoY 0.10 -Zoom 1.27 -Saida thumbnails/teste-pregador.jpg
& ./thumbnails/render-thumbnail.ps1 -Modelo cinematografico -Imagem referencias-visuais/moses.png -Chamada @('What did','Moses see?') -Contexto 'JOHN 1:18' -Saida thumbnails/teste-cinematografico.jpg
& ./thumbnails/render-thumbnail.ps1 -Modelo historico -Imagem midia/corporate-prayer/gathering.png -Chamada @('When the','church','prayed') -Contexto 'ACTS 1:14' -FocoX 0.82 -FocoY 0.5 -Saida thumbnails/teste-historico.jpg
```

## Fontes dos exemplos

- Retrato de Jeffrey Homstad extraído aos 16min42s de *Corporate Prayer*. [Gravação original no SermonAudio](https://www.sermonaudio.com/sermons/121726053525542).
- Moisés na fenda da rocha. Ilustração original gerada por IA para a edição *What Did Moses See?*.
- Igreja reunida em oração. Ilustração original gerada por IA para *Corporate Prayer*, usada como representação artística de Atos 1:14.
- [Painel do ZIP](referencias-anexadas.jpg) para estudo de composição e tipografia. As imagens de terceiros no painel são referências visuais.
