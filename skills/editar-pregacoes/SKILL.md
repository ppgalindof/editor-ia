---
name: editar-pregacoes
description: Recebe o link de uma pregação do canal, baixa a fonte, edita em inglês no estilo de What Did Moses See?, exporta o MP4 para YouTube em exports e entrega título, descrição, hashtags e tags no chat. Use para novas pregações e revisões deste canal.
---

# Editar pregações para o canal

## Do link à entrega

1. Use o link da pregação como ponto de partida. Identifique a gravação e baixe a melhor versão de áudio e vídeo oferecida por um meio de download autorizado pela fonte. Salve o original em uma subpasta de `midia` identificada pela pregação. Se o link só permitir reprodução ou exigir acesso indisponível, peça um arquivo ou um link com download acessível. Reutilize o original se já estiver no projeto.
2. Execute a montagem descrita abaixo. Prefira o corte de 5 a 10 minutos quando a mensagem sustentar essa duração.
3. Crie `exports` na raiz do projeto se necessário. Exporte o vídeo final como `exports/<titulo-em-ingles>.mp4`, usando um nome descritivo e uma nova versão quando houver um arquivo diferente com o mesmo nome. Use MP4 com Fast Start, vídeo H.264 High Profile progressivo em 4:2:0 e áudio AAC-LC estéreo a 48 kHz. Para SDR, use Rec. 709. Para um corte horizontal, use 16:9 com resolução adequada à fonte e preserve sua taxa de quadros. Use bitrate variável ajustado à resolução e à taxa de quadros. A referência para 1080p SDR até 30 fps é 8 Mbps. [Recomendações de codificação do YouTube](https://support.google.com/youtube/answer/1722171).
4. Confira se o arquivo final abre, decodifica até o fim e mantém o sincronismo. Coloque a thumbnail 16:9 ao lado do vídeo em `exports`, com nome correspondente. Use a skill `$thumbnails-tomoteros` para escolher o modelo e conferir a legibilidade.
5. Entregue no próprio chat os links do MP4 e da thumbnail, a duração final e quatro blocos prontos para copiar, todos em inglês. Escreva um **título** fiel ao argumento do corte, uma **descrição** que contextualize a mensagem e a passagem e credite o nome do pregador, o nome oficial da igreja, o título original da pregação e a data em que foi pregada, **hashtags** temáticas com `#` e **tags** relevantes separadas por vírgulas para o campo do YouTube Studio. Use capítulos quando ajudarem a navegar e valide os tempos na exportação. Para os créditos, confira o vídeo, a descrição original e, quando necessário, a página oficial da igreja. A data deve ser a da pregação. Use a data de publicação somente quando a fonte confirmar que coincide com a da pregação. Preserve a grafia oficial dos nomes e do título original. Se algum dado continuar sem confirmação, sinalize a pendência no chat e peça a informação ao usuário. Encerre o fluxo com a entrega local para o usuário subir o vídeo.

Planeje um corte de **5 a 10 minutos** para os próximos vídeos quando o conteúdo sustentar essa duração. Termine mais cedo se alongar o corte exigir repetição ou prejudicar o ritmo. Defina a duração após mapear o argumento, os trechos fortes e o contexto necessário. A faixa é uma preferência editorial e se aplica às próximas edições. O corte aprovado de referência tem 2min07s.

Use a voz original e prepare a edição, a tipografia, a thumbnail e os textos do YouTube em inglês. Legendas corridas são opcionais, conforme o pedido. Mantenha a transcrição com tempos como material de trabalho.

## Montagem

1. Leia a transcrição integral e examine a gravação. Confira no áudio as entradas e saídas selecionadas, os nomes, os termos teológicos e as citações bíblicas. Registre intervalos de origem e posição no corte.
2. Use uma pergunta ou frase forte da própria pregação para abrir. Construa contexto, desenvolvimento, clímax e aplicação ou conclusão com trechos que sustentem a mesma tese. Preserve o sentido original ao reordenar falas. Deixe pausas expressivas e dê espaço aos argumentos relevantes para a duração escolhida.
3. Alterne o pregador com ilustrações que acompanhem a fala. Planeje a entrada, o movimento e a saída de cada plano em torno de uma palavra, ação ou mudança de ideia. Prefira enquadramentos complementares, continuidade de luz, máscaras suaves e movimento de câmera discreto. Use tipografia animada para conceitos e momentos de virada ao longo do vídeo.
4. Durante a leitura da Bíblia, mostre a referência e as palavras em inglês realmente pronunciadas. Revele cláusulas em sequência, no ritmo da voz, e deixe tempo para ler. Confira livro, capítulo, versículo e tradução. Identifique alusões e traduções próprias conforme a fala e evite atribuir comentários do pregador ao texto bíblico.
5. Priorize a voz na mixagem. Use música original ou licenciada conforme o ritmo do trecho. Prefira DaVinci Resolve quando disponível, com pregação, transições, tipografia, voz e trilha em faixas separadas. Use FFmpeg quando necessário para compor e exportar. Confira cortes, citações, legibilidade, sincronismo, áudio, duração e decodificação do MP4 final.

## Direção visual e entrega

Use a versão inglesa de **What Did Moses See?** como referência de ritmo visual. No projeto editor-ia, o vídeo fica em `english/What-Did-Moses-See.mp4` e o painel em `referencias-visuais/index.html`. Consulte também o guia de estilo do projeto e a galeria em `motion graphics/index.html` quando estiverem disponíveis. O exemplo combina luz quente e sombras azuladas, serifas claras, destaques dourados e cenas com espaço livre para a tipografia. Aos 00:09, a abertura da rocha conduz à imagem de Moisés durante Êxodo 33. Aos 01:30, a imagem do cenáculo antecede a revelação de João 14:9.

Consulte as imagens usadas em edições recentes e priorize imagens inéditas para cada pregação. Reutilize uma imagem específica quando a continuidade de uma série ou outra necessidade editorial clara justificar. Combine imagens geradas para a passagem com imagens encontradas na internet conforme o conteúdo. Pesquise pinturas, fotografias, mapas e acervos quando uma fonte existente ajudar a ilustrar a fala. Confirme a licença para o uso pretendido e registre o autor, o link e a licença das imagens externas utilizadas.

Crie uma pasta de referências visuais com imagens produzidas, links das fontes consultadas e notas sobre como as referências orientam a edição. Ordinary Folk, Art of the Title, Motionographer e BibleProject são pontos de partida. Registre créditos, licenças e uso de ilustrações geradas por IA.

Entregue o MP4, o projeto ou timeline com os recursos necessários, a transcrição, o roteiro e decisões de edição, os gráficos reutilizáveis, a thumbnail 16:9 e os textos para YouTube. Para a thumbnail, use uma imagem legível em tamanho pequeno, com um elemento central, frase curta em inglês e contraste alto. Confira se o texto e a imagem representam o assunto do corte. Informe a duração escolhida e qualquer limitação real da entrega.
