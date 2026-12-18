---
name: editar-pregacoes
description: Edita e revisa pregações Tomoteros em inglês a partir de link ou arquivo, com MP4, capa e metadados para YouTube.
---

# Corte Tomoteros

1. Confira na fonte pregador, igreja oficial, título original, data da pregação e URL. Preserve a grafia e distinga publicação de pregação. Sinalize dados incertos. Reutilize a gravação correta ou salve o melhor download autorizado em `midia/<id>/source.mp4`. Se faltar acesso, peça o arquivo.
2. Na raiz use `./scr/editor.ps1 <id> COMANDO`. Confira `estado`. Para SermonAudio use `retomar --url LINK`. Se a página exigir navegador, abra Download e consulte a seção SermonAudio em `docs/fluxo.md` na raiz. Para arquivo local use `retomar`. Leia a íntegra uma vez em blocos de segundos com `ler 0 1200`, `ler 1200 2400` etc. Use `buscar 'frase'` e `tempos 375 390` para precisão. Confira áudio, cortes, nomes e citações. SRT só a pedido.
3. Preserve voz e sentido teológico. Abra com fala forte, desenvolva contexto, clímax e aplicação. Mire 5–10 minutos sem enchimento. Tudo em inglês, legendas corridas só a pedido.
4. Alterne pregador, imagens e tipografia animada conforme a fala. Luz quente, sombras azuladas, serifa marfim e dourado. Nas leituras, revele por cláusulas as palavras pronunciadas e a referência. Confira tradução e diferencie paráfrases e comentários. Planeje as imagens pelos trechos escolhidos e priorize fotografias, obras, mapas e vídeos de acervos online licenciados, com buscas agrupadas por tema. Prefira Wikimedia Commons, museus, bibliotecas e bancos de mídia com licença adequada. Varie as imagens entre vídeos. Use frames da pregação ou motion graphics quando atenderem à narrativa. Gere imagens por IA somente em último caso, quando não encontrar material adequado para uma cena relevante. Guarde referências, autor, URL, licença e eventual uso de IA na pasta da edição.
5. Consulte `acervo` para comparar as imagens. Para 16:9 SDR a 30 ou 29,97 fps use o modelo FFmpeg com timeline XML. Use Resolve para outras montagens ou projeto nativo. Escreva `plano.txt` em segundos da fonte. Alterne `+verso`, `+rodape` e `+destaque`. Use `auto` para falas únicas ou tempo manual. Asterisco destaca a linha.

```text
> 30.4 43.76 The first petition
@ 30.5 43.65 sermon.png
+verso 36.75 43.7 70 MATTHEW 6:9 | 37.01 Our Father which art in heaven, | auto *hallowed be thy name.
```

6. Confira com `plano`. Use `render Nome-Ingles` ou ajuste a montagem à fonte. MP4 Fast Start, H.264 High progressivo 4:2:0, 16:9, FPS original, resolução adequada, Rec.709 SDR, AAC-LC estéreo 48 kHz. Voz acima da trilha original ou licenciada. Preserve versões. O render já valida perfil e decodificação integral. Para outro export use `validar exports/Nome.mp4`. Use `previa exports/Nome.mp4 2 35 90` com tempos do corte e abra `previa.working.jpg`. Confira também sincronismo, transições, gráficos, som e duração.
7. Use $thumbnails-tomoteros. Nas capas use exclusivamente imagem real do pregador ou imagem licenciada encontrada na internet. Guarde a capa e fonte em `thumbnails/<Nome>/` e copie a capa para `exports/`. Guarde timeline ou projeto, mídias, transcrição, decisões, gráficos e créditos. Entregue links do MP4 e JPEG, duração, limitações e quatro blocos em inglês no chat. Título fiel, descrição com contexto bíblico e os cinco créditos do passo 1, hashtags e tags separadas por vírgulas. Publicação pelo usuário.
