---
name: publicar-youtube
description: Prepara metadados em inglês, consulta a agenda e programa um corte final Tomoteros no YouTube. Aceita também prévia local sem envio.
---

# Publicação Tomoteros

1. Na raiz do editor-ia, confira `midia/<id>/creditos.json`. Preserve pregador, igreja oficial, título original, data da pregação e URL pública. Diferencie data do sermão, inferências e data de upload. Confira licenças, atribuições, classificação infantil e eventual conteúdo sintético realista.
2. Crie `midia/<id>/publicacao.local.json` conforme [o modelo](../../docs/youtube.md). Escreva título fiel, contexto bíblico e aplicação em inglês, créditos de arte exigidos, hashtags e tags. O script acrescenta os cinco créditos e hashtags. Execute `./scr/youtube.ps1 prever <id> Nome-Ingles` e confira o resultado. Para pedidos só de texto ou prévia, termine aqui.
3. No fluxo automático autorizado, o pipeline usa `./scr/youtube.ps1 agendar-producao <id> Nome-Ingles` para agendar o vídeo principal e o Short no mesmo horário. Para envio isolado do principal, use `./scr/youtube.ps1 agendar <id> Nome-Ingles` mediante pedido explícito. Confira o MP4 e JPEG corretos e `review.local.json` com `decision: approved` após revisão. Use a primeira vaga a partir de amanhã às 18h em America/Sao_Paulo, inclusive sábados e domingos. O script aguarda e verifica a programação localmente. Não altere outros vídeos.
4. Informe o horário de Brasília e link somente conforme a resposta do serviço. Se faltar OAuth, houver erro ou estado incerto, informe a etapa e preserve o registro local. Consulte `docs/youtube.md` para conexão e retomada. Nunca cole tokens no chat ou Git e nunca reenvie às cegas.
5. Quando confirmar o agendamento de uma nova pregação principal em uma tarefa isolada, pergunte se o usuário quer criar um Short de até 1 minuto dessa edição. Em caso de aceite, use $shorts com o mesmo ID e nome-base. No fluxo completo, o Short já faz parte da entrega.
