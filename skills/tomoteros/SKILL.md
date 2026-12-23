---
name: tomoteros
description: Coordena uma nova edição completa Tomoteros a partir de link ou gravação, do corte à programação no YouTube e à oferta de Short. Para revisões e entregas isoladas use a skill da etapa.
---

# Produção Tomoteros

Na raiz do editor-ia, execute `./scr/editor.ps1 <id> estado`. Reutilize o progresso dessa pregação. Siga o pedido atual e leia cada skill necessária uma vez, pela pasta `skills/<nome>/SKILL.md`.

Para uma nova edição pelo aplicativo, selecione o MP4 ou cole o link do SermonAudio em `EditorIA.exe` e clique em Iniciar produção. O Python busca os créditos e o download oficial para links, usando o navegador auxiliar quando a página exigir. Para arquivos locais, os créditos são opcionais no início e podem ser preenchidos antes da publicação, sem repetir a montagem. Pela CLI use `./scr/pipeline.ps1 enqueue --job <id> --name Nome-Ingles --url LINK` ou `--file CAMINHO`, acrescentando `--publish` quando o fluxo completo autoriza. Use `--config .local/pipeline-config.json` quando a CLI editorial estiver configurada. Execute `run --job <id>` e retome com `resume --job <id>` após decisões bloqueadas. O worker aguarda todas as operações determinísticas; resolva apenas a pendência indicada em `status`. Os pacotes editoriais ficam em `.local/pipeline/jobs/<id>/<fase>/`. Consulte `docs/operacao-producao.md` para comandos e contratos. Para tarefas isoladas ou material existente, preserve os comandos das skills.

Para novos jobs, use Resolve Studio pela API local de Python. O worker compila tempos e mídias, chama o Codex automaticamente para decisões editoriais e aplica o plano validado à timeline sem uma chamada adicional ao modelo. Acompanha montagem, prévia, revisões delimitadas e render final com checkpoints. Se a prévia pedir ajuste, o worker monta e revisa automaticamente; `targeted_revision` aciona uma nova versão com a transcrição reutilizada. Uma decisão `human_review` exige informação ou autorização que o worker não possui, ou uma falha persistente após as tentativas configuradas.

1. Use $editar-pregacoes para conferir a fonte, selecionar e montar o corte. Use $recursos-visuais no planejamento das cenas, com preferência pela ilustração animada e texto sincronizado com a fala no estilo aprovado.
2. Use $thumbnails-tomoteros com o mesmo nome-base da exportação. Confira a capa, o resultado final e os créditos antes de prosseguir.
3. Para uma edição nova completa, use $publicar-youtube. O dono autorizou agendar automaticamente no canal vinculado o vídeo recém-finalizado na primeira data livre a partir de amanhã, inclusive fins de semana, às 18h de Brasília. Confirme direitos de uso e revisão editorial antes do envio. Respeite pedidos de entrega local ou revisão antes de publicar. Nunca varra o acervo para publicar vídeos anteriores.
4. Responda em português com links do MP4 e JPEG, duração, limitações e situação real no YouTube. Inclua o link do vídeo e o horário confirmado quando houver. Entregue em inglês título, descrição completa, hashtags e tags separadas por vírgulas. Se o canal estiver desconectado, conclua os arquivos e metadados e indique como retomar.
5. Assim que o agendamento do vídeo principal for confirmado, na entrega pergunte ao usuário: **Quer que eu crie um Short de até 1 minuto desta edição?** Se aceitar, retome a mesma pregação pelo ID e nome-base e execute $shorts. A oferta também vale quando a programação do vídeo principal é confirmada em uma retomada. Se o usuário recusar, encerre a entrega do vídeo principal. Em caso de agendamento pendente, aguarde a confirmação antes de fazer a oferta.

Revisar um corte, uma capa ou o texto isoladamente não autoriza envio, substituição nem reagendamento.
