# Manual do editor Tomoteros

Execute os comandos na raiz do projeto. Para cada pregação escolha um identificador com letras ASCII, números, hífen ou sublinhado. Os exemplos usam `tema`. Guarde a fonte e a transcrição juntas em `midia/tema/`.

Para novas produções, `EditorIA.exe` ou `./scr/pipeline.ps1` coordenam o fluxo de forma persistente, com decisões editoriais delimitadas e trabalho local independente. Consulte [operação de produção](operacao-producao.md). Os comandos abaixo permanecem disponíveis para tarefas isoladas e compatibilidade.

## Instalação

Para configurar um clone novo, siga o [guia de instalação e migração](instalacao.md).

Use Python 3.11 ou mais recente, curl, FFmpeg e FFprobe. Para a transcrição e a montagem instale `faster-whisper` e `numpy` no ambiente Python. O modelo Whisper `base` precisa estar no cache local ou ser indicado por caminho com `--modelo`. Use `--cpu` na transcrição sem CUDA. A montagem integrada exige uma GPU com NVENC e FFmpeg com libass. O lançador PowerShell também usa o ambiente do projeto vizinho `../transcritor` quando disponível. Para outro ambiente defina `$env:EDITOR_PYTHON` com o executável. Com as dependências no PATH, `python scr/editor.py` aceita os mesmos argumentos do lançador.

## SermonAudio

```powershell
./scr/editor.ps1 tema estado
./scr/editor.ps1 tema retomar --url 'https://www.sermonaudio.com/sermons/1218261422136495'
```

O editor tenta ler a página pública e escolhe a maior resolução anunciada nos links oficiais de download do mesmo ID. Confira a resolução real em `estado`. Para baixar sem transcrever, use `baixar URL`. Se a fonte local já existir sem vínculo, confirme a correspondência e use `baixar URL --so-creditos`. Para outra plataforma, obtenha o download autorizado e coloque-o em `source.mp4`.

Quando o site exigir navegador, o agente abre a página, seleciona **Download** e salva em `midia/tema/pagina.local.txt` só as linhas relevantes do instantâneo visível, mantendo cada link junto de sua URL. Use o título de nível 1, os links de pregador e igreja, a linha Data ou Date e os links de vídeo. A estrutura é a seguinte.

```text
- heading "Título original" [level=1]
- link "Pregador":
  - /url: /speakers/123
- link "Igreja":
  - /url: /broadcasters/igreja
- row "Data 13 de dez. de 2026 dom.":
- link "Baixar 720p Vídeo":
  - /url: <URL oficial completa de download>
```

Repita o comando com a URL original. Também é possível passar `--pagina arquivo.txt` ou `--video URL_OFICIAL`. Uma URL de vídeo isolada deixa os créditos pendentes. O editor preserva dados preenchidos em `creditos.json`. Confira `title`, `preacher`, `church`, `preached` e `source` antes de produzir a descrição em inglês. Nunca substitua a data da pregação pela data de upload. Uma captura expirada precisa ser renovada. Mantenha links temporários fora do Git.

## Transcrição e seleção

```powershell
./scr/editor.ps1 tema transcrever
./scr/editor.ps1 tema ler 0 1200
./scr/editor.ps1 tema ler 1200 2400
./scr/editor.ps1 tema ler 2400
./scr/editor.ps1 tema buscar 'before we ask'
./scr/editor.ps1 tema tempos 390 398
```

A transcrição única fica em `transcript.jsonl` com tempos por palavra. Gere `source.en.srt` apenas sob demanda com `srt`. Uma revisão existente diferente é preservada. A leitura agrupa a fala completa em blocos de 60 segundos. O limite final é exclusivo. A busca ignora pontuação e atravessa segmentos. Use `--pagina 2` para outras ocorrências. Em `tempos`, a barra indica o fim da última palavra do segmento. Confirme cortes e citações no áudio.

## Imagens e motion graphics

`./scr/editor.ps1 tema acervo` indexa as mídias locais em `.local/acervo.json`, reutilizando registros se tamanho e data não mudaram. Compara a pasta atual com as demais usando SHA-256 para igualdade e dHash de 64 bits para semelhança. Confira visualmente os alertas de até seis bits de diferença. Alterações de enquadramento e tipografia podem escapar da comparação. Nenhum arquivo é apagado. Para buscar pelo nome use `acervo prayer --limite 20`. Registre autoria, licença, URL e uso de IA nas notas de edição.

Depois de selecionar os cortes, agrupe as necessidades visuais por tema. Pesquise primeiro em acervos licenciados, aproveite frames da gravação e use a biblioteca de motion graphics. Baixe apenas os materiais que serão usados e confira a licença. Gere imagens por IA somente se uma cena relevante permanecer sem referência visual adequada. Essa ordem reduz chamadas de geração e mantém a variedade das imagens.

Crie `midia/tema/plano.txt` em UTF-8 com tempos em segundos da fonte. O exemplo combina os três estilos.

```text
> 30.4 43.76 The first petition
@ 30.5 43.65 sermon.png
+rodape 30.65 36.72 66 MATTHEW 6:9 | 30.75 After this manner | 34.28 *therefore pray ye:
+verso 36.75 43.70 70 MATTHEW 6:9 | 37.01 Our Father which art in heaven, | auto *hallowed be thy name.
> 376.43 413.7 Before we ask
+destaque 378.9 385.7 100 DAVID R HETHORN | 379.4 Before we ask | 382.2 *for anything
```

- `>` abre um corte com início, fim e título. A ordem define a montagem.
- `@` coloca uma imagem PNG ou JPEG da pasta por pelo menos 1,4 segundo, com zoom subpixel de 5,5% e dissolução suave. A imagem sem cartão ocupa toda a tela.
- `+imagem` usa a mesma estrutura de tempos e linhas dos demais cartões. Deve estar inteiramente dentro de um único `@` do mesmo corte. A imagem é enquadrada no lado direito e fundida a um fundo escuro à esquerda. As frases em marfim e dourado são reveladas por cláusula no ritmo da voz e dissolvem junto com a imagem. Use a origem da arte ou uma imagem cujo assunto fique bem no recorte à direita. Prefira frases curtas de até aproximadamente 30 caracteres por linha e confira a prévia.
- `+verso` ou `+` revela cláusulas em sequência. `+destaque` usa escala e `+rodape` entra lateralmente sobre uma faixa. Depois dos tempos vêm tamanho de fonte e rótulo opcional. Cada barra separa uma linha, com tempo de entrada e texto. O asterisco destaca a linha.
- `auto` usa o início de uma frase única na transcrição dentro do cartão. Se houver zero ou várias ocorrências, ajuste o intervalo ou informe o tempo manual. O alinhamento não verifica traduções bíblicas. Confira o texto, a referência, a duração e as margens.
- [Plano da última edição](../exemplos/midia/hallowed-be-thy-name/plano.txt) e [notas das imagens](../exemplos/midia/hallowed-be-thy-name/Edit-notes.md). Para reproduzir a montagem obtenha a fonte e reconstitua a imagem de domínio público indicada nas notas.

Exemplo do estilo aprovado para *What Is True Repentance?*, de Joel Beeke, com a obra de Jusepe de Ribera, *The Tears of Saint Peter* (ca. 1612–13, domínio público, [Metropolitan Museum of Art](https://commons.wikimedia.org/wiki/File:The_Tears_of_Saint_Peter_MET_DP286357.jpg)). Use a obra original na pasta de produção.

```text
> 623.22 653.82 Repentance arises from a broken heart
@ 627.47 640.48 peter-original.jpg
+imagem 627.72 640.20 60 DR. JOEL BEEKE | 627.88 Repentance arises from | 629.38 *a heart broken over sin, | 631.72 *a heart thirsting after God, | 634.62 a godly sorrow | 636.72 that works repentance | 638.24 *and cannot do without God.
```

## Renderização e retomada

```powershell
./scr/editor.ps1 tema plano
./scr/editor.ps1 tema retomar --nome Nome-Ingles
./scr/editor.ps1 tema previa exports/Nome-Ingles.mp4 2 35 90
```

`plano` verifica tempos e arquivos. `retomar` lê o progresso local e executa o que falta até a próxima decisão editorial. Depois de iniciado o render, repita `./scr/editor.ps1 tema retomar` em caso de interrupção. Sem plano, o editor para após transcrever. Para outra versão indique um novo nome. Use `render Nome-Ingles` para montar diretamente um plano pronto.

| Etapa | Comportamento ao retomar |
| --- | --- |
| Download | Continua o arquivo parcial se URL, tamanho e validador HTTP coincidirem e o servidor aceitar Range. Caso contrário reinicia a transferência. |
| Transcrição | Preserva o JSONL concluído. Uma transcrição interrompida recomeça do início. |
| Capítulos e música | Reaproveita capítulos completos compatíveis e a trilha da mesma duração e versão. Alterações podem invalidar o cache. |
| MP4 | Remonta o arquivo temporário, verifica perfil, duração e decodificação e preserva entregas existentes. |

O editor codifica os capítulos com o perfil final e tenta copiar o vídeo ao juntar e mixar o áudio. Se a cópia falhar, recodifica uma vez e valida novamente. Para forçar esse caminho use `--recodificar`. A timeline XML em `midia/tema/render/` liga os capítulos e a música. Os gráficos ficam incorporados aos capítulos, com ASS e plano disponíveis para edição. Preserve a pasta para manter os vínculos. Use o Resolve para um projeto nativo com faixas independentes quando necessário.

O modelo mantém a taxa de 30 ou 29,97 fps (30000/1001) da fonte e renderiza 1080p quando a fonte tem pelo menos 1080 linhas, ou 720p nos demais casos compatíveis. A timeline registra a resolução de saída e indica NTSC quando a taxa é fracionária. A validação confere a resolução e compara a taxa de quadros como razão exata.

Para rever um export use `validar exports/Nome-Ingles.mp4`. A prévia reúne até 16 tempos da montagem em `midia/tema/previa.working.jpg`. Confira voz, cortes, gráficos, sincronismo e os [modelos de capa](referencias/capas.md). Na produção completa, siga para a [programação no YouTube](youtube.md) após essa revisão. Comandos de renderização isolados terminam na entrega local.

## Short após agendamento

Depois de confirmar a programação do vídeo principal, ofereça um Short de até 60 segundos da mesma edição. Com o aceite, retome o plano, a transcrição e a timeline do vídeo principal para localizar um trecho completo e reconstruir a composição vertical. O Short pode ser criado por recorte de um trecho contínuo do MP4 final ou da gravação original. Os tempos pertencem ao arquivo indicado no comando.

```powershell
./scr/editor.ps1 tema shorts exports/Nome-Ingles.mp4 15.2 52.8 Nome-Ingles-Short --foco-x 0.5
./scr/editor.ps1 tema validar-short exports/Nome-Ingles-Short.mp4
```

O recorte conserva a taxa original compatível e exporta em 1080×1920 com até 60 segundos. Ajuste `--foco-x` e `--foco-y` entre 0 e 1. A opção `--ass` recebe gráficos verticais com tempos relativos ao Short. Para cenas com texto incorporado no vídeo principal ou mudanças de enquadramento, monte de novo a partir dos materiais de origem. Siga [a skill shorts](../skills/shorts/SKILL.md) para a seleção e a revisão visual. Entregue o MP4 localmente após o aceite.

## Testes

Execute `python -B -m unittest discover -s tests -v` na raiz. Para testar também a interrupção, retomada, cópia e recodificação, defina `$env:EDITOR_INTEGRATION='1'` com NVENC, FFmpeg e NumPy disponíveis. Os testes usam pastas temporárias. A comparação com a edição anterior exige os arquivos locais.

### Como medir a economia

Execute `python -B tests/test_editor.py` para validar o fluxo. Acrescente `--medir` com `tiktoken` instalado para contar tokens das transcrições locais. O pacote de medição é opcional.

Compare o mesmo conteúdo com `tiktoken` e `o200k_base`, usando UTF-8 e quebras LF. Em *Hallowed Be Thy Name*, as 6.459 palavras ocuparam 7.795 tokens em blocos, 14.774 em SRT e 94.466 em JSONL. Em *Corporate Prayer*, as 4.570 palavras ocuparam 5.455, 10.660 e 64.912 tokens respectivamente. Os testes verificam a sequência de palavras. Essa medição cobre texto de entrada, sem estimar o custo total das edições.

## Receitas históricas

Os scripts em `scr/receitas/` documentam decisões específicas e dependem dos respectivos arquivos locais.

### What Did Moses See?

Receita da pregação de Johnathan Brown sobre João 1:18, com corte final em inglês de 2min07s. Veja [notas de edição](../exemplos/english/Edit-notes.md), [roteiro](../exemplos/edicao/roteiro.md) e [fontes](../exemplos/edicao/fontes.md).

- `montagem.py` gera os clipes e a transcrição a partir da gravação do pregador, identificada pelo ID no nome do arquivo em Downloads, e de `edicao/palavras.jsonl`.
- `finalizar.py` gera a primeira versão e a trilha instrumental.
- `english_edit.py` e `english_titles.py` geram a versão em inglês com transições e tipografia.

Execute os scripts na raiz com os insumos originais disponíveis. O resultado de referência em inglês está em `english/What-Did-Moses-See.mp4` na instalação de produção.

### Why the Church Prays Together

Receita da pregação *Corporate Prayer*, de Jeffrey Homstad, Grace Bible Church of Conway, em 16 de dezembro de 2026, com corte de 6min45s. [Fonte da pregação](https://www.sermonaudio.com/sermons/121726053525542) · [Notas de edição](../exemplos/midia/corporate-prayer/Edit-notes.md).

- `corporate_prayer.py` usa `midia/corporate-prayer/source.mp4`, `transcript.jsonl`, as duas ilustrações na pasta e a referência de luz cadastrada em [catálogo de motion graphics](referencias/motion-graphics/fontes.json). Gera capítulos renderizados, trilha, vídeo final, thumbnail e dados de edição.
- `corporate_prayer_timeline.py` usa os capítulos e a trilha para gerar o XML de timeline compatível.



### Hallowed Be Thy Name

As receitas `hallowed_be_thy_name.py` e `hallowed_be_thy_name_timeline.py` documentam a edição de David R Hethorn. Para novas revisões, prefira o plano e o editor atual. Scripts históricos podem substituir resultados de suas próprias edições. Execute-os em uma cópia isolada.
