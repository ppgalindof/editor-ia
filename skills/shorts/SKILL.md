---
name: shorts
description: Cria um Short vertical em inglês de até 60 segundos de uma pregação Tomoteros editada, automaticamente no fluxo completo ou por pedido isolado.
---

# Shorts Tomoteros

1. Retome o mesmo ID e nome-base da edição. Na raiz do editor-ia, execute `./scr/editor.ps1 <id> estado`. Confira o MP4 principal, `plano.txt`, a transcrição e a timeline em `render/<Nome>.json`. Escolha uma fala forte e autossuficiente da edição principal, com abertura imediata e conclusão dentro de 60 segundos. Preserve a voz original, a ordem lógica e o sentido teológico. Utilize a gravação original e os recursos da edição para reconstruir a composição vertical sempre que necessário.
2. Monte em 9:16, preferencialmente 1080×1920, com o pregador bem enquadrado e sem cortar rosto, gestos importantes ou texto. Adapte as ilustrações e os motion graphics aprovados na skill $recursos-visuais ao enquadramento vertical. Revele as palavras em inglês junto da imagem, usando frases curtas, espaço para leitura e margens para os controles do Shorts. Confira cada mudança de plano. Use legendas corridas se o usuário pedir.
3. Para trecho contínuo com enquadramento fixo, use os segundos do arquivo escolhido. O comando local permite ajustar o foco de 0 a 1 e aplicar gráficos ASS verticais com tempos relativos ao início do Short.

   Para uma edição principal concluída pelo pipeline, `./scr/pipeline.ps1 derive-short --job <id>` prepara o primeiro candidato válido já selecionado. Em novos jobs Resolve, o Codex escolhe o foco e a composição vertical, monta pelo MCP e revisa a prévia antes do render final; o Python acompanha e valida. Confira o movimento do pregador e ajuste o enquadramento quando necessário.

```powershell
./scr/editor.ps1 <id> shorts exports/Nome-Ingles.mp4 15.2 52.8 Nome-Ingles-Short --foco-x 0.5
./scr/editor.ps1 <id> validar-short exports/Nome-Ingles-Short.mp4
```

   Acrescente `--ass midia/<id>/shorts.working.ass` para gráficos novos em 1080×1920. Se o trecho exigir vários cortes, mudanças de enquadramento ou cenas ilustradas incompatíveis com o recorte direto, reconstrua a montagem com FFmpeg ou Resolve e use `validar-short` no arquivo final. Preserve 30 ou 29,97 fps da fonte compatível, H.264 High progressivo, Rec.709 SDR, AAC-LC estéreo 48 kHz e Fast Start.
4. No fluxo de produção completo, salve um Short automaticamente em `shorts/<Nome>-Short-01.mp4`. Preserve os tempos utilizados, decisões e créditos em `midia/<id>/shorts.local.txt` ou no resultado do pipeline. Revise a duração, o áudio, o enquadramento e os gráficos em prévia vertical. Entregue o link do MP4, a duração, o título em inglês e eventuais limitações.
5. Com publicação habilitada no fluxo completo, agende o Short no mesmo horário do vídeo principal. A aceitação de uma oferta de Short em uma tarefa isolada autoriza a edição local. O envio desse Short isolado exige pedido explícito.
