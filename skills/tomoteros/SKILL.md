---
name: tomoteros
description: Coordena uma nova edição completa Tomoteros a partir de link ou gravação, do corte à programação do vídeo principal e do Short no YouTube. Para revisões e entregas isoladas use a skill da etapa.
---

# Produção Tomoteros

Na raiz do editor-ia, execute `./scr/editor.ps1 <id> estado`. Reutilize o progresso dessa pregação. Siga o pedido atual e leia cada skill necessária uma vez, pela pasta `skills/<nome>/SKILL.md`.

Para uma nova edição pelo aplicativo, selecione o MP4 ou cole o link do SermonAudio em `EditorIA.exe` e clique em Iniciar produção. O Python busca os créditos e o download oficial para links, usando o navegador auxiliar quando a página exigir. Para arquivos locais, os créditos são opcionais no início e podem ser preenchidos antes da publicação, sem repetir a montagem. Pela CLI use `./scr/pipeline.ps1 enqueue --job <id> --name Nome-Ingles --url LINK` ou `--file CAMINHO`, acrescentando `--publish` quando o fluxo completo autoriza. Use `--config .local/pipeline-config.json` quando a CLI editorial estiver configurada. Execute `run --job <id>` e retome com `resume --job <id>` após decisões bloqueadas. O worker aguarda todas as operações determinísticas; resolva apenas a pendência indicada em `status`. Os pacotes editoriais ficam em `.local/pipeline/jobs/<id>/<fase>/`. Consulte `docs/operacao-producao.md` para comandos e contratos. Para tarefas isoladas ou material existente, preserve os comandos das skills.

Para novos jobs, use o DaVinci Resolve Studio. O Codex planeja a composição de cada corte usando a transcrição e quadros da gravação e das ilustrações. O Python monta pela API local e renderiza diretamente os arquivos de entrega. Revise os dois vídeos na etapa editorial final. `targeted_revision` aciona uma correção delimitada em nova versão com a transcrição reutilizada. `human_review` ou falha persistente exige intervenção. Use prévias intermediárias se a produção exigir avaliação antes da exportação ou se o job já estiver configurado para esse fluxo.

1. Use $editar-pregacoes para conferir a fonte, selecionar e montar o corte. Use $recursos-visuais no planejamento das cenas, com preferência pela ilustração animada e texto sincronizado com a fala no estilo aprovado.
2. Use $thumbnails-tomoteros com o mesmo nome-base da exportação. Confira a capa, o resultado final e os créditos antes de prosseguir.
3. Para uma edição nova completa, use $publicar-youtube. O dono autorizou agendar automaticamente no canal vinculado o vídeo principal e o Short para a mesma primeira data livre a partir de amanhã, inclusive fins de semana, às 18h de Brasília. Confirme a aprovação editorial antes do envio. Respeite pedidos de entrega local ou revisão antes de publicar. Nunca varra o acervo para publicar vídeos anteriores.
4. Responda em português com links do MP4 e JPEG, duração, limitações e situação real no YouTube. Inclua o link do vídeo e o horário confirmado quando houver. Entregue em inglês título, descrição completa, hashtags e tags separadas por vírgulas. Se o canal estiver desconectado, conclua os arquivos e metadados e indique como retomar.
5. A produção completa salva um Short de até 1 minuto em `shorts/`. Informe o link do MP4 junto dos arquivos principais e inclua o link do Short no YouTube quando o agendamento for confirmado.


Revisar um corte, uma capa ou o texto isoladamente não autoriza envio, substituição nem reagendamento.
