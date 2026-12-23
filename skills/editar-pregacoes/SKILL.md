---
name: editar-pregacoes
description: Seleciona, edita e revisa o corte em inglês de pregações Tomoteros, da gravação ao MP4 e à timeline. Para a produção completa use tomoteros.
---

# Corte Tomoteros

1. Confira na fonte pregador, igreja oficial, título original, data da pregação e URL. Preserve a grafia e distinga publicação de pregação. Sinalize dados incertos. Reutilize a gravação correta ou salve o melhor download autorizado em `midia/<id>/source.mp4`. Se faltar acesso, peça o arquivo.
2. Na raiz use `./scr/editor.ps1 <id> COMANDO`. Confira `estado`. Para SermonAudio use `retomar --url LINK`. Se a página exigir navegador, abra Download e consulte a seção SermonAudio em `docs/fluxo.md` na raiz. Para arquivo local use `retomar`. Leia a íntegra uma vez em blocos de segundos com `ler 0 1200`, `ler 1200 2400` etc. Use `buscar 'frase'` e `tempos 375 390` para precisão. Confira áudio, cortes, nomes e citações. SRT só a pedido.
3. Preserve voz e sentido teológico. Abra com fala forte, desenvolva contexto, clímax e aplicação. Mire 5–10 minutos sem enchimento. Tudo em inglês, legendas corridas só a pedido. No pipeline, use os blocos compactos e as âncoras verbais dos contratos editoriais; o alinhador local resolve os tempos e só encaminha ambiguidades para revisão.
4. Use $recursos-visuais para planejar ilustrações, transições e versículos sincronizados com os trechos escolhidos. Prefira a composição aprovada de ilustração em tela cheia com zoom subpixel e motion graphics revelando as próprias palavras do pregador. Preserve referências e licenças na pasta da edição.
5. Para nova produção 16:9 SDR a 30 ou 29,97 fps use o backend Resolve Studio pela API local de Python. O Python transforma `plano.txt` em manifesto com tempos e ativos; a fase `timeline` do Codex dirige câmera, composição, Fusion, transições e mixagem. O Python aplica as decisões, chama a revisão da prévia e executa as correções e a exportação do projeto aprovado. O modelo FFmpeg com timeline XML permanece para tarefas isoladas legadas. Escreva `plano.txt` em segundos da fonte. Combine `@` com `+imagem` para texto animado sobre a ilustração e alterne os demais momentos com `+verso`, `+rodape` e `+destaque`. Use `auto` para falas únicas ou tempo manual. Asterisco destaca a linha.

```text
> 30.4 43.76 The first petition
@ 30.5 43.65 sermon.png
+imagem 36.75 43.65 64 MATTHEW 6:9 | 37.01 Our Father which art in heaven, | auto *hallowed be thy name.
```

6. Confira com `plano`. No pipeline, acompanhe o render Resolve e preserve DRP/DRT. Nas receitas isoladas use `render Nome-Ingles` ou ajuste a montagem à fonte. MP4 Fast Start, H.264 High progressivo 4:2:0, 16:9, FPS original, resolução adequada, Rec.709 SDR, AAC-LC estéreo 48 kHz. Voz acima da trilha original ou licenciada. Preserve versões. O render já valida perfil e decodificação integral. Para outro export use `validar exports/Nome.mp4`. Use `previa exports/Nome.mp4 2 35 90` com tempos do corte e abra `previa.working.jpg`. Confira também sincronismo, transições, gráficos, som e duração.
7. Preserve o projeto ou timeline, mídias, transcrição, decisões, gráficos e créditos. Informe ao fluxo $tomoteros o ID, nome-base do export, duração, resultado da revisão e restrições. Em revisão local, entregue apenas o que foi pedido.
