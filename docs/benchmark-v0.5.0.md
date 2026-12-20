# Auditoria e benchmark da evolução v0.5.0

## Baseline e inventário

Base local `c152972`, precedida de `9c279bc` (tag v0.4.0). A suíte existente passou com 27 testes (11 fluxo com NVENC, 5 editor e 11 YouTube). O estado do Git tinha quatro commits locais à frente do remoto e mídias não rastreadas. A implementação preserva todo esse material.

Ambiente observado no Windows NT 10.0.26300, 16 processadores lógicos, RTX 4050 Laptop GPU com 6.141 MiB de VRAM e cerca de 357 GB livres em C:. Consultas CIM a CPU/RAM foram bloqueadas pelo ambiente, valores não inferidos. Python 3.13.12, NumPy 2.5.5, faster-whisper 1.2.1, SQLite 3.50.4 e FFmpeg 4.4.1. Codex CLI 0.174.0, autenticação ChatGPT existente e opções `exec --json`, `--output-schema`, `--output-last-message` e `--sandbox read-only` verificadas pelo help.

| Lacuna inicial | Implementação |
| --- | --- |
| Agente coordenava progresso de render e publicação | Fila local com worker sequencial, estado atômico, locks, etapas e logs. |
| Decisões editoriais em texto livre e tempos por palavra | Contratos JSON, bloco/âncora, alinhamento exato/aproximado e compilação para plano anterior. |
| Catálogo apenas por nomes e fingerprint | SQLite com evidência, aprovação, busca textual/FTS, deduplicação e histórico. |
| Revisão visual e técnica dispersa | QA persistido em JSON e mosaico de até 16 pontos. |
| Sem interface local de início | EditorIA.exe com link/arquivo, configuração, andamento, cancelamento e retomada. |
| Métricas agregadas do chat | Métricas de eventos CLI e tempo local por etapa. |
| Publicação sem comprovação de direitos no script | Gate de direitos e aprovação editorial; agendamento existente reutilizado. |

## Comparação observada

O baseline histórico de Beeke registrou 162 respostas do modelo, 163.883 tokens de entrada nova, 21.271.594 de cache e 18.644 de saída, total bruto 21.454.121 e indicador auxiliar 182.527. Render e publicação concentraram 76 respostas e 12.956.405 tokens brutos, mas apenas 17.152 tokens auxiliares. O novo worker executa essas operações sem chamadas editoriais intermediárias. A redução do volume bruto é uma oportunidade demonstrada pela arquitetura, sem extrapolar cobrança.

| Medição | Entrada nova | Cache | Saída | Bruto | Auxiliar |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline, edição completa | 163.883 | 21.271.594 | 18.644 | 21.454.121 | 182.527 |
| CLI, teste estruturado mínimo (sintético) | 22.291 | 0 | 69 | 22.360 | 22.360 |
| CLI, seleção real Beeke (uma invocação autorizada) | 34.245 | 0 | 688 | 34.933 | 34.933 |
| Reprodução local do plano anterior, decisões reutilizadas | 0 | 0 | 0 | 0 | 0 |

O teste real de seleção retornou cinco trechos com 489,25 s, quatro candidatos a Shorts e âncoras resolvidas localmente. A entrada nova e saída da etapa de seleção no baseline eram 27.701; a nova execução isolada utilizou 34.933, portanto essa fase, medida isoladamente, não demonstrou economia. O overhead observado no teste mínimo da CLI motivou combinar direção e metadados no modo automatizado. A economia integral de 45–90 mil tokens auxiliares e aproximadamente 30 respostas permanece hipótese a validar em uma rotina inteira. A CLI forneceu um evento de uso por invocação, mas não forneceu número confiável de respostas internas do modelo. O custo monetário e a franquia não foram medidos.

## Verificação de compatibilidade local

Uma reprodução de teste do plano anterior de Beeke foi executada com fonte e transcrição já existentes, novos nomes de artefatos e publicação desativada, conforme a seção de testes do guia. O render frio do novo job levou 270,773 s; fonte, transcrição, seleção reutilizada, direção, metadados, plano, thumbnail e Shorts desativados somaram aproximadamente 4,1 s de operações locais. QA levou 8,021 s na primeira execução. A retomada após revisão preservou o MP4 (uma tentativa de render), com apenas etapas de validação ou decisão repetidas por alterações de código durante o desenvolvimento.

O resultado de teste passou em H.264 High, 1280×720, 29,97 fps, 580,314 s, Rec.709, AAC-LC 48 kHz estéreo, Fast Start, sincronismo de duração e decodificação integral, −15,7 LUFS e pico −1,6 dBFS. A capa 1920×1080 e o mosaico de 16 quadros foram conferidos. A avaliação direta integral de áudio e movimento não foi realizada; revisão limitada ao plano preservado, métricas e amostras. Nenhum vídeo foi uploadado ou programado nesse teste.

Foram comparados também cinco planos locais sem gerar novas edições, com leitura, parse e compactação da transcrição. Tempos são de preflight, não de render total, e não servem como comparação end-to-end.

| ID | Fonte (s) | Corte (s) | Blocos | Cortes | Cartões | Arte | Tempo local (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 12182613253627 | 2771,31 | 506,31 | 47 | 13 | 36 | 16 | 0,090 |
| 121826135684232 | 2070,06 | 562,97 | 35 | 12 | 34 | 13 | 0,075 |
| 1218262237584642 | 1319,72 | 540,71 | 22 | 17 | 46 | 16 | 0,069 |
| 1219261016176462 | 3839,39 | 580,25 | 64 | 10 | 16 | 3 | 0,061 |
| hallowed-be-thy-name | 3052,10 | 591,87 | 51 | 11 | 27 | 16 | 0,068 |

O operador esclareceu que a tarefa é criar o fluxo e o executável, e não produzir novas edições. Não foram iniciadas novas produções de pregação após esse esclarecimento. A validação final segue por fixtures sintéticas, testes automatizados e autoteste da interface.

Resultado final: 34 testes passaram (11 de fluxo com NVENC, 5 do editor, 7 do pipeline e 11 do YouTube). As fixtures sintéticas exercitam o caminho de contratos estruturados, render, capa, Shorts, QA, aprovação local, retomada sem recodificar e bloqueio de publicação. O executável foi compilado com PyInstaller 6.16.0 e seu autoteste confirmou a raiz do projeto, o script do worker e Tcl 8.6.15. A avaliação integral da qualidade em cinco novas produções continua pendente, de modo que a entrega é candidata a v0.5.0.

## Limitações e próximas medições

- A CLI está funcional e a seleção real foi medida, mas uma produção completa com todas as decisões novas da CLI ainda precisa de benchmark representativo em rotina normal. Os números acima descrevem cenários distintos; não são uma promessa de economia de créditos.
- A pesquisa externa de fonte ou arte ainda pode exigir intervenção quando o acesso ou licença é incerto. Direitos e autorização de publicação são obrigatórios antes de envio real.
- A montagem vertical automática apresenta um candidato recortado e gráficos introdutórios. Reenquadramentos variáveis e ilustrações verticais complexas continuam exigindo a revisão/edição da skill Shorts.
- Embeddings, modelos locais adicionais e otimizações NVENC por preset ficam para avaliação posterior, após medir benefícios reais. Nenhuma assinatura ou API paga nova foi instalada.
- O benchmark integral de cinco produções novas e a aprovação editorial direta de áudio ficaram pendentes. O estágio de desenvolvimento não deve ser incluído no custo rotineiro.
