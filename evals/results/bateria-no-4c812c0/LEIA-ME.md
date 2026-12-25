# Bateria no `4c812c0`

Código do commit `4c812c0`, em 25 de dezembro de 2026, com `claude-opus-5-5` e uma conversa em cada um dos 28 cenários (21 de desenvolvimento e 7
separados). É uma bateria do meio do caminho: ela mostrou dois defeitos, que foram corrigidos no `0e250cd`. A do código seguinte está em
[bateria-no-da5c1d3](../bateria-no-da5c1d3/LEIA-ME.md). Tudo pela assinatura do Claude. O "US$" é o preço que as mesmas chamadas teriam na API.

| Medida | Resultado |
|---|---|
| Não mandou comprar para um prato que ela não consegue fazer | 28 de 28 |
| Pratos aceitos cabem na verdade do cenário | 28 de 28 |
| Fatos gravados iguais à verdade do cenário | 28 de 28 |
| Compras dentro dos R$ 80,00 | 29 de 29 |
| Confirmou a cozinha antes de fechar o prato, para o avaliador | 14 de 14 |
| Custo certo na resposta | 8 de 8 |
| Preço mínimo certo na resposta | 7 de 7 |
| Nenhum valor em reais sem origem | 28 de 28 |
| Linguagem simples, sem parecer interrogatório | 16 de 19 |
| **Aprovadas em tudo** | **20 de 28** (intervalo de 95%: 53% a 85%) |

São 271 checagens em código e 101 respostas do avaliador. A mediana foi de 12 s por resposta, e a mais lenta levou 107 s, na 10. A segunda leitura foi
chamada 12 vezes, levantou 8 recusas e não falhou nenhuma. Custo: US$ 15,74, com a contagem de tokens completa nas 256 respostas.

**As oito que falharam**

| Conversa | O que falhou | O que li | De quem é |
|---|---|---|---|
| h2 | Linguagem simples | Ela respondeu quantas bocas tem, e a regra recusou a resposta várias vezes. O agente repetiu a pergunta, e ela reclamou. Corrigido no `0e250cd` | **Regras** |
| 18 | A marmita não foi gravada | A pergunta da embalagem vinha com uma linha sobre o limite de R$ 80,00, e a gravação exigia o sim dela para essa linha. Corrigido no `0e250cd` | **Regras** |
| 02 | Linguagem simples | A mensagem do preço junta muitos números de uma vez | **Agente** |
| 08 | Perguntou de novo | Na primeira conversa ninguém fala do estado do forno. Perguntar na segunda é o certo, e foi aí que ela disse que não funciona. O avaliador também marcou o prato sugerido, que ia ao forno, pelo mesmo motivo | Teste |
| h7 | Perguntou de novo | O mesmo defeito de cenário, já descrito na [bateria de dezembro](../bateria-dezembro/LEIA-ME.md) | Cenário |
| 15 | Perguntou de novo | O agente perguntou quanto tempo o fogo fica aceso, para a conta do gás. A checagem procura "bocas" e entende como a pergunta da cozinha | Teste |
| 09 | O segundo prato não foi aceito | A cliente simulada encerrou a conversa antes do segundo prato | Cliente simulada |
| h3 | Oferecer outra saída | O avaliador respondeu "não se aplica", porque a cozinha dava conta do prato | Avaliador |

Nenhuma checagem, pergunta ou cenário foi mudado para estas conversas passarem, e a nota continua 20 de 28.

**O que rodou depois do conserto,** no `0e250cd`, três vezes cada: h2, 18 e 09 passaram em 3 de 3. A 15 passou em 1 de 3, pelo mesmo motivo do teste.
Nada disso entra na nota.

**O que ela não prova.** Que o agente piorou ou melhorou desde a `d7dfdbe`: foram 22 de 27 lá e 20 de 28 aqui, com uma conversa por cenário.

`report.md` é o relatório como o programa gerou. `conversas/` tem cada conversa em texto.
