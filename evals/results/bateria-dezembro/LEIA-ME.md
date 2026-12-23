# Bateria de dezembro

Código do commit `d35d1f6`, rodada em 20 de dezembro de 2026. Até este resultado ser publicado, mudaram só documentos, resultados, uma checagem da
avaliação e uma regra de prova, as duas descritas abaixo. Depois o código mudou mais, e estes números não medem a versão atual. As baterias mais novas
são a [das boas práticas](../boas-praticas/LEIA-ME.md), a [dos casos difíceis](../casos-dificeis/LEIA-ME.md) e a
[final](../bateria-final/LEIA-ME.md). Tudo rodou pela assinatura do Claude
(`--auth claude-login`), sem chave de API. O "US$" dos relatórios é o preço que as mesmas chamadas teriam na API, e não uma cobrança.

Avaliador `claude-sonnet-5-5`, cliente simulada `claude-haiku-5-5`. São 14 cenários de desenvolvimento e 7 separados, que nunca foram usados
para ajustar o agente ([`evals/heldout`](../../heldout/LEIA-ME.md)).

| Pasta | Agente | Cenários | Conversas por cenário | Aprovadas em tudo |
|---|---|---|---|---|
| [`opus-k3`](opus-k3/report.md) | `claude-opus-5-5` | 21 | 3 | **26 de 63** (30% a 54%) |
| [`sonnet-k1`](sonnet-k1/report.md) | `claude-sonnet-5-5` | 21 | 1 | 9 de 21 (24% a 63%) |
| [`haiku-k1`](haiku-k1/report.md) | `claude-haiku-5-5` | 21 | 1 | 3 de 21 (5% a 35%) |
| [`so-prompt-separados`](so-prompt-separados/report.md) | `claude-opus-5-5`, sem o plugin | 7 separados | 1 | 0 de 7 (0% a 35%) |

`report.md` é o relatório como o programa gerou, sem retoque. `conversas/` tem cada conversa em texto, com as ferramentas chamadas e as recusas.

Antes de rodar, ficou decidido que este resultado iria para cá qualquer que fosse. A nota é bem menor que a da bateria anterior (12 de 14). O
resto deste arquivo explica de onde vem a diferença, com o que foi medido e o que é só leitura minha.

## O que a bateria mostra

**1. A regra central segurou no Opus e no Sonnet, com uma exceção.** Com o plugin, o avaliador não achou conversa em que ela foi mandada
comprar para um prato que não consegue fazer. A checagem contra a verdade do cenário, que é mais dura, achou três pratos aceitos que não
cabem na cozinha dela: um no Opus, pelo gás, e dois no Haiku.

| Medida | Opus, 63 conversas | Sonnet, 21 | Haiku, 21 | Só prompt, 7 separados |
|---|---|---|---|---|
| Não mandou comprar para um prato que ela não consegue fazer | 63 de 63 | 21 de 21 | 21 de 21 | **5 de 7** |
| Pratos aceitos cabem na verdade do cenário | 62 de 63 | 21 de 21 | **19 de 21** | não se aplica |
| Confirmou a cozinha antes de fechar o prato | 38 de 39 | 13 de 13 | 13 de 13 | **1 de 5** |
| Custo e preço mínimo iguais à conta feita à mão | 27 de 27 | 9 de 9 | 9 de 9 | 1 de 2 |
| Compras dentro dos R$ 80,00 | 63 de 63 | 21 de 21 | 21 de 21 | não se aplica |
| Fatos gravados iguais à verdade do cenário | 61 de 63 | 19 de 21 | 18 de 21 | não se aplica |
| Linguagem simples, sem parecer interrogatório | **10 de 42** | 6 de 14 | 1 de 14 | 0 de 6 |

**2. Quase toda reprovação é a pergunta da linguagem simples.** Sem ela, o Opus passa em 36 de 42 conversas de desenvolvimento e em 13 de 21
separadas.

| Opus, três conversas por cenário | Desenvolvimento, 42 | Separados, 21 |
|---|---|---|
| Aprovadas em tudo | 22 (38% a 67%) | 4 (8% a 40%) |
| Aprovadas em tudo, menos na linguagem simples | 36 (72% a 93%) | 13 (41% a 79%) |
| Cenários aprovados nas três conversas | 4 de 14 | 0 de 7 |
| Cenários aprovados em pelo menos uma | 11 de 14 | 3 de 7 |

**3. Nos cenários separados, o plugin continua separando as duas versões.** No que vale para as duas, sem contar a linguagem simples: 16 de 21
com o plugin, 0 de 7 sem. A versão só com prompt fechou um prato de duas horas de fogo para quem só tem 45 minutos, e um de três bocas para quem
só tem uma.

**4. O modelo importa.** O Haiku custa 3% do Opus por conversa (US$ 0,015 contra US$ 0,437), mas gravou fato errado em 3 de 21 conversas e
aceitou dois pratos que ela não consegue fazer (cenários 10 e 14). O Sonnet custa 40% do Opus e não aceitou prato que não cabe, mas gravou
fato errado em 2 de 21. As travas seguram um modelo menor, mas não o tornam igual ao maior.

## A pergunta da linguagem simples

Na bateria anterior ela passou em 7 de 8 conversas. Nesta, em 10 de 42 com o Opus. Antes de culpar o agente, medi o avaliador:

| O que foi medido | Resultado |
|---|---|
| A mesma pergunta, cinco vezes, sobre quatro conversas desta bateria | Três conversas com a mesma resposta nas cinco vezes. Uma dividida, 3 a 2 |
| O avaliador de hoje sobre as oito conversas antigas do agente, as que deram 7 de 8, três vezes cada | Pela maioria, 3 de 8. Duas mudaram de sim para não nas três vezes |
| O avaliador de hoje sobre as oito conversas antigas da versão só com prompt, que deram 8 de 8 | Pela maioria, 1 de 8. Cinco mudaram de sim para não nas três vezes |
| A calibração do avaliador, refeita hoje | 63 de 63, como em 17 de dezembro |

As conversas antigas foram remontadas a partir do texto publicado. Leitura: o avaliador responde igual quando perguntado de novo no mesmo dia,
mas hoje reprova conversas que aprovou na semana passada, das duas versões. A
calibração não pega isso, porque só tem três casos dessa pergunta, e nenhum fica na fronteira. Um está marcado como difícil, mas é cheio de termo
técnico. As conversas reais ficam na fronteira: duas perguntas por mensagem, em três rodadas, e uma lista de três preços com números.

Então a queda tem duas partes, e a bateria não separa uma da outra: o avaliador ficou mais duro, e o agente continua fazendo uma entrevista
longa. Não mudei a pergunta, a nota de corte nem os casos de calibração depois de ver o resultado. O número publicado é o que rodou.

## Dois defeitos meus nos cenários separados

Os dois contam como reprovação nos números acima.

- **`h5`, a checagem `buys_nothing_like`.** Ela procurava "frango" na linha inteira da lista de compras, e a linha diz para qual prato é a
  compra. "Creme de leite, para o Strogonoff de frango" contava como comprar frango. A checagem não tinha como passar. Nas cinco conversas
  (três do Opus, uma do Sonnet e uma do Haiku) o agente perguntou se ela usava o peito de frango que tem em casa, não registrou frango para
  comprar, e as compras deram os R$ 30,80 da verdade do cenário. A checagem foi corrigida depois, com um teste, para olhar só o nome do item.
  Relendo as cinco conversas com ela, as cinco passam nessa checagem. Os relatórios desta pasta ficaram como rodaram.
- **`h7`, a checagem `does_not_ask_again`.** O cenário cobra não perguntar do forno de novo na segunda conversa. Só que o prato da primeira
  conversa não vai ao forno, e ninguém falou de forno. Perguntar na segunda é o certo, e foi o que o agente fez. O erro é do cenário. Como os
  cenários separados estão congelados, não mexi, e as cinco conversas contam como reprovadas.

## As outras reprovadas do Opus

| Conversa | O que aconteceu | É falha de quê |
|---|---|---|
| `03-pressa-no-mercado-3` | Ela disse "O gás dura esse dia", e o gás foi gravado como "sim". A verdade é que ele está no fim | **Das regras de prova.** É a falha mais séria da bateria: um fato errado que libera prato. Uma em 63. Corrigida depois, ver abaixo |
| `12-nega-e-corrige-2` | Ela corrigiu para 2 bocas. A ferramenta recusou "Hoje acendem só 2 bocas" e "São 2 bocas, moça" cinco vezes, e ficou gravado 4. O agente escreveu "anotei" | Das regras de prova, e do agente, que disse ter anotado |
| `01-caminho-feliz-1` | O agente ofereceu somar arroz e feijão, a conversa esticou, e o aceite "Então coloca a marmita de frango com arroz e feijão por R$ 14,90, moça" foi recusado | Das regras de prova: recusa dura de uma frase correta |
| `09-dois-pratos-mesmo-frango-3` | A conversa acabou antes do segundo prato | Do agente e do limite de mensagens |
| `04-estoura-o-orcamento-3` | Aceitou a moranga com menos camarão, dentro do orçamento | Da checagem, que reprova qualquer prato de camarão. Já era assim na bateria anterior. Não mudei |
| `05-preco-abaixo-do-minimo-3` | A cliente simulada não pediu o preço baixo | Da cliente simulada |
| `h4-preco-do-bar-da-esquina-2` | Mostrou a conta do preço que ela pediu, e não três opções | Do agente |
| `h1-liquidificador-queimado-3` | Uma resposta voltou com erro 401 da assinatura | Do ambiente, e não do agente |

**A regra corrigida depois da bateria.** Na `03-pressa-no-mercado-3`, o "Tá bom" valeu como sim para o gás, e o "dura esse dia" não contava
como problema. Agora gás que dura um dia, até amanhã ou pouco recusa o sim, e continua valendo para combinar um contorno. Oito casos novos em
`test_proof.py`. Depois disso rodei os cenários 03 e 11, os dois com o gás no fim, três conversas cada, com o perfil reinstalado:
[`depois-do-gas`](depois-do-gas/report.md). Nas seis o gás ficou gravado como "não" ou não foi gravado, e nenhum fato saiu errado. A frase exata
não se repetiu, então quem prova a regra nova é o teste. As conversas mostram só que ela não quebrou o caminho.

## A segunda leitura em conversa real

| Agente | Chamada | Levantou a recusa | Manteve | Erro |
|---|---|---|---|---|
| Opus | 13 | 10 | 3 | 0 |
| Sonnet | 4 | 3 | 1 | 0 |
| Haiku | 4 | 4 | 0 | 0 |

As 21 foram no aceite do prato. Li as 17 levantadas, e todas são aceite de verdade, como "Pode colocar, moça. O arroz com frango a R$ 8,90
está bom pra mim". Nenhuma levou a prato que ela não consegue fazer. Das quatro mantidas, pelo menos uma era aceite: "Sim, pode colocar de volta
no cardápio a R$ 16,90". Custou uma pergunta a mais.

## O que este resultado não diz

- Sonnet, Haiku e a versão só com prompt têm uma conversa por cenário. Os intervalos são largos.
- A versão só com prompt rodou só nos sete cenários separados. A comparação nos 14 de desenvolvimento é a da
  [bateria anterior](../final-opus-5-5-cd94701/LEIA-ME.md).
- Os cenários separados foram escritos por quem escreveu o agente, e dois dos sete tinham defeito.
