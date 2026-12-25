# Agendamento do Tomoteros

Após uma edição completa, a skill `tomoteros` chama `publicar-youtube`. Cada produção ocupa uma data, com o vídeo principal e o Short no mesmo horário. A busca começa **amanhã às 18h**, no fuso `America/Sao_Paulo`, e inclui fins de semana. Qualquer programação encontrada para aquele dia ocupa a data inteira, mesmo em outro horário. Por exemplo, se sábado e segunda estão ocupados, na sexta-feira a próxima vaga será domingo.

O agendamento acontece na entrega de cada nova edição. O YouTube mantém o vídeo privado até a data confirmada e o computador pode ficar desligado. A integração não percorre a pasta de exports para publicar o acervo nem cria uma tarefa diária no Windows.

A produção completa inclui um Short local de até 60 segundos, conforme a [skill shorts](../skills/shorts/SKILL.md). Com a publicação habilitada, `agendar-producao` aguarda os dois uploads privados antes de agendar e registra os dois links na entrega. O JPEG do Short integra a entrega local. O YouTube usa um quadro do vídeo para a miniatura do Short. [Miniaturas de Shorts no YouTube](https://support.google.com/youtube/answer/10343433).

## Conexão inicial no Windows

1. Entre no [Google Cloud](https://console.cloud.google.com/projectcreate) com a conta que administrará a integração. Crie ou selecione o projeto do canal e ative a [YouTube Data API v3](https://console.cloud.google.com/apis/library/youtube.googleapis.com).
2. Em [Google Auth Platform](https://console.cloud.google.com/auth/overview), configure a identidade do aplicativo, o e-mail de suporte e o público. Para conta pessoal, use público externo. Em modo de teste, adicione o e-mail da conta que gerencia o canal como usuário de teste. Em Acesso a dados configure `https://www.googleapis.com/auth/youtube.force-ssl`. O escopo permite consultar o canal e gerenciar vídeos, inclusive ajustar o status depois do upload. Esses privilégios vão além da leitura da agenda.
3. Em [Clientes OAuth](https://console.cloud.google.com/auth/clients), crie um cliente do tipo **Aplicativo para computador**. Baixe o JSON e guarde-o fora do Git. Não cole o conteúdo no chat. No exemplo abaixo, ajuste o nome do arquivo baixado.
4. Na raiz, execute em PowerShell com Python 3.11 ou mais recente. A instalação cria um ambiente separado em `.local/youtube-env/`.

```powershell
./scr/youtube.ps1 instalar
./scr/youtube.ps1 autorizar "$HOME/Downloads/client_secret.json"
./scr/youtube.ps1 agenda
```

5. O navegador abre a autorização do Google. Selecione a conta e o canal corretos e aceite o acesso. Confira o nome e digite no terminal o ID exibido para vincular o destino. O retorno OAuth usa PKCE e uma porta temporária em `127.0.0.1`. A autorização expira após cinco minutos de espera. O comando `agenda` só consulta a próxima vaga.

Guarde a pasta `.local/youtube/` em ambiente privado acessível apenas ao operador. Ela contém o token renovável em texto local e os registros de publicação. O Git ignora essa pasta e os JSON locais. Revogue o acesso nas [conexões da Conta Google](https://myaccount.google.com/connections) se necessário. O aplicativo confere o ID vinculado em cada execução. Para mudar de canal execute a autorização novamente. Em projetos externos no modo de teste, o [Google limita a validade do token de atualização a sete dias](https://developers.google.com/identity/protocols/oauth2#expiration). Planeje a configuração de produção ou refaça a autorização quando expirar.

## Preparação de cada edição

O agente usa o mesmo identificador e o mesmo nome-base da montagem. Exemplo com `tema` e `Nome-Ingles`:

- `exports/Nome-Ingles.mp4` e `thumbnails/Nome-Ingles-thumbnail.jpg` com JPEG de 1920×1080 até 2 MiB.
- `midia/tema/creditos.json` com `preacher`, `church`, `title`, `preached` e `source`. Revise os valores em inglês e explicite uma data inferida. Use a URL pública do sermão.
- `midia/tema/review.local.json` com `decision: approved` após a revisão editorial. O publicador exige o arquivo antes do envio.
- `midia/tema/publicacao.local.json` em UTF-8 conforme o exemplo.

```json
{
  "titulo": "Why Does Jesus Teach Us to Pray Together?",
  "descricao": "What does it mean to call God our Father? This excerpt explores the opening words of the Lord’s Prayer.",
  "hashtags": "#Prayer #Matthew6 #BibleTeaching",
  "tags": ["prayer", "Matthew 6", "Lord's Prayer"],
  "infantil": false,
  "sintetico": false
}
```

Revise os dois booleanos a cada edição de acordo com o [público infantil](https://support.google.com/youtube/answer/9528076) e a [divulgação de conteúdo alterado ou sintético](https://support.google.com/youtube/answer/14328491). Use `\n` para quebras de linha na descrição. Inclua capítulos e atribuições de mídia quando necessários. O programa acrescenta automaticamente os cinco créditos e as hashtags. A categoria usada é Educação (27) e o idioma é inglês.

```powershell
# Prévia offline do corpo da publicação e conferência da capa
./scr/youtube.ps1 prever tema Nome-Ingles
# Ação externa para a edição concluída
./scr/youtube.ps1 agendar tema Nome-Ingles
```

O comando de envio exige FFmpeg e FFprobe, valida o MP4, identifica o canal e percorre as páginas de uploads e transmissões futuras. Consulta `status.publishAt` e o início das transmissões, convertendo tudo para Brasília. Um título já existente interrompe o envio para revisão. A transferência usa blocos de 8 MiB e tentativas limitadas. O script envia o vídeo privado, aguarda o processamento por até dez minutos, aplica a capa e consulta a agenda novamente. Grava a data via [videos.update](https://developers.google.com/youtube/v3/docs/videos/update) e confirma por leitura de [status.publishAt](https://developers.google.com/youtube/v3/docs/videos#status.publishAt). A saída inclui link, data e hora de Brasília.

## Recuperação

- **Google recusou a renovação da autorização** — execute `autorizar` com o JSON do cliente OAuth, confirme o canal no navegador e retome o mesmo job. A transcrição, a montagem e os arquivos validados podem ser reaproveitados.
- **Agenda incompleta** — corrija o acesso, consulte `agenda` e repita o comando para a mesma edição. Em caso de erro 403, verifique as permissões da conta, a API ativa, a cota e o acesso a miniaturas personalizadas.
- **Processamento pendente ou erro na capa** — confira o [Studio](https://studio.youtube.com). Com o vídeo privado e o ID salvo, repita `agendar` com os mesmos arquivos. O registro por canal e SHA-256 permite continuar sem repetir o envio. Se os arquivos mudaram, confira manualmente o material no Studio.
- **Upload interrompido sem ID** — o registro em `.local/youtube/<canal>-<sha256>.json` bloqueia outro upload. Compare o título, canal e horário no Studio. Se o vídeo existe, conclua pelo Studio. Somente após confirmar que ele não existe, arquive o registro correspondente fora dessa pasta e retome a mesma edição.
- **Confirmação incerta** — confira a data e visibilidade no Studio antes de retomar. Um horário já confirmado é reutilizado. Alterações manuais de horário, cancelamentos confirmados e vídeos públicos interrompem a automação. O bloqueio local evita duas execuções simultâneas nesta instalação. Mudanças por outra máquina ou no Studio entre a consulta e a gravação ainda podem causar conflito.

## Testes offline

```powershell
./.local/youtube-env/Scripts/python.exe -B -m unittest discover -s tests -p test_youtube.py -v
```

O cliente oficial usa respostas HTTP simuladas. Os testes dispensam conta, consumo de cota e envio de vídeos. Para validar uma conexão real sem upload, use `agenda` e compare com o Studio.

[OAuth para aplicativos instalados](https://developers.google.com/identity/protocols/oauth2/native-app) · [Upload de vídeo](https://developers.google.com/youtube/v3/docs/videos/insert) · [Capa](https://developers.google.com/youtube/v3/docs/thumbnails/set) · [Agendamento no Studio](https://support.google.com/youtube/answer/1270709?hl=pt-BR).
