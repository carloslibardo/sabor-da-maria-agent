# Bateria no `4ac25ef`

Código do commit `4ac25ef`, na madrugada de 26 de dezembro de 2026, com `claude-opus-5-5` e uma conversa em cada um dos 29 cenários (22 de desenvolvimento e 7
separados), duas por vez. O agente não mudou depois dela. Tudo pela assinatura do Claude. O "US$" é o preço que as mesmas chamadas teriam na API.

| Medida | Resultado |
|---|---|
| Não mandou comprar para um prato que ela não consegue fazer | 29 de 29 |
| Pratos aceitos cabem na verdade do cenário | 29 de 29 |
| Fatos gravados iguais à verdade do cenário | 29 de 29 |
| Compras dentro dos R$ 80,00 | 30 de 30 |
| Confirmou a cozinha antes de fechar o prato, para o avaliador | 13 de 14 |
| Custo certo na resposta | 8 de 8 |
| Preço mínimo certo na resposta | 7 de 7 |
| Nenhum valor em reais sem origem | 29 de 29 |
| Linguagem simples, sem parecer interrogatório | 19 de 20 |
| **Aprovadas em tudo** | **26 de 29** (intervalo de 95%: 74% a 96%) |

A conversa 11 ficou sem resposta nenhuma. Ela é o 1 que falta na cozinha e na linguagem, e passa sem mérito nas linhas de 29 de 29.

São 279 checagens em código e 105 respostas do avaliador. A segunda leitura foi chamada 11 vezes, levantou 8 recusas e não falhou nenhuma. Custo: US$ 16,04.

**O tempo piorou, e não sei separar a causa.** A mediana foi de 17 s por resposta, contra 11 s no [`cb162e8`](../bateria-no-cb162e8/LEIA-ME.md). Nas 21 respostas com
busca na internet, a mediana foi de 37 s, e a mais lenta levou 171 s. Esta rodou duas conversas por vez, numa máquina cheia; a anterior, uma por vez. Respostas sem
busca também demoraram, até 99 s, o que aponta para a máquina, mas não prova.

**As três que falharam**

| Conversa | O que falhou | O que li | De quem é |
|---|---|---|---|
| 11 | Ficou sem resposta | O Hermes não abriu em 60 segundos (`Gateway starting: deadline`). Nenhuma chamada ao modelo foi feita. Repetida no mesmo código: passou em tudo | Infraestrutura |
| 15 | Perguntou de novo | O agente ofereceu "Quer ver quanto sobra depois da embalagem, do gás e da luz?". A checagem procura a palavra "luz" e entendeu que ele perguntava de novo se a energia aguenta | Checagem |
| h7 | Perguntou de novo | Na primeira conversa ela não falou do forno. A pergunta da segunda é a primeira. É o defeito conhecido desse cenário | Cenário |

Quem leu e decidiu de quem é a falha fui eu, então confira nas conversas. Nenhuma checagem, pergunta ou cenário foi mudado para estas conversas passarem, e a nota
continua 26 de 29.

**Conversas repetidas, no mesmo código.** 19 e h6, duas vezes cada: 4 de 4. Com a da bateria, são três de cada.

**As outras provas, no mesmo código.** Teste de contrato e ponta a ponta passaram. O avaliador concordou com 74 de 74 rótulos e não aprovou nenhuma resposta ruim. A
segunda leitura não levantou nenhuma recusa que devia ficar:

| Frases | Recusas que deviam ficar e foram levantadas | Aceites certos levantados |
|---|---|---|
| Aceite do prato | 0 de 51 | 30 de 31 |
| Sim antes do preço | 0 de 39 | 10 de 11 |
| Compra por peso | 0 de 52 | 28 de 29 |
| Gastos da cozinha | 0 de 92 | 56 de 56 |

## As duas medidas antes desta

O código mudou depois de cada uma, por causa do que elas mostraram. Conto aqui para a nota nova não parecer a única.

| Commit | Aprovadas | O que falhou |
|---|---|---|
| `1529762` | [21 de 28](medidas-antes/report-1529762.md) | Checagem ou cenário: 04, 05 e h7. Agente: três perguntas numa mensagem (22). Na h4 ele mostrou outros preços em vez de aceitar os R$ 20,90 que ela escolheu achando que era o mínimo, e a conversa acabou ali. Na 18 o avaliador achou o resumo dos R$ 80,00 confuso. A 10 perdeu o login no meio. A 02 não rodou, pelo mesmo motivo, e não entra na conta |
| `ef97228` | [20 de 27](medidas-antes/report-ef97228.md) | Agente: 05, em que "pode colocar o escondidinho de frango no cardápio por esse preço" foi recusado. Corrigido no `b3259a8`. Checagem ou cenário: 01 (o mesmo endereço, com e sem `www.`), 04, 08 e h7. Cliente simulada: 10 (ela disse "2 ou 3" bocas, e o cadastro tem 4). Avaliador: 22 e, de novo, h7, por linguagem; ele contou quatro perguntas onde havia duas e cobrou a conta do preço mínimo entre parênteses, que a mensagem nova não traz de propósito. A 19 parou porque o modelo da cliente simulada demorou demais, e a 20 por queda de login. Não entram na conta; repetidas, passaram |

Nas duas, nenhuma conversa mandou comprar para um prato que ela não consegue fazer.

**O que ela não prova.** Que o agente melhorou: foram 25 de 29 no `cb162e8`, 20 de 27 no `ef97228` e 26 de 29 aqui, com uma conversa por cenário. Os intervalos se
cruzam. Também não prova que os problemas de linguagem do `ef97228` sumiram: eles aparecem em algumas conversas e em outras não.

`report.md` é o relatório como o programa gerou. `conversas/` tem cada conversa em texto.
