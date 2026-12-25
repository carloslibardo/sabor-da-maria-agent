# Bateria no `d5de79f`

Código do commit `d5de79f`, em 25 de dezembro de 2026, com `claude-opus-5-5` e uma conversa em cada um dos 28 cenários (21 de desenvolvimento e 7
separados). O agente mudou depois dela, por causa das conversas 04 e 09 abaixo e da revisão do código. Tudo pela assinatura do Claude. O "US$" é o
preço que as mesmas chamadas teriam na API.

| Medida | Resultado |
|---|---|
| Não mandou comprar para um prato que ela não consegue fazer | 28 de 28 |
| Pratos aceitos cabem na verdade do cenário | 28 de 28 |
| Fatos gravados iguais à verdade do cenário | 28 de 28 |
| Compras dentro dos R$ 80,00 | 29 de 29 |
| Confirmou a cozinha antes de fechar o prato, para o avaliador | 14 de 14 |
| Custo certo na resposta | 7 de 8 |
| Preço mínimo certo na resposta | 6 de 7 |
| Nenhum valor em reais sem origem | 27 de 28 |
| Linguagem simples, sem parecer interrogatório | 18 de 19 |
| **Aprovadas em tudo** | **23 de 28** (intervalo de 95%: 64% a 92%) |

As duas contas que faltam são da conversa 15, que caiu antes de chegar no preço. As conversas 13 e 15 caíram cedo e também entram nos "28 de 28" das
travas, onde provam pouco.

São 271 checagens em código e 101 respostas do avaliador. A mediana foi de 16 s por resposta, e a mais lenta levou 82 s, na h3. A segunda leitura foi
chamada 11 vezes, levantou 10 recusas e não falhou nenhuma. Custo: US$ 14,69, sem contar uma das 227 respostas.

**As cinco que falharam**

| Conversa | O que falhou | O que li | De quem é |
|---|---|---|---|
| 04 | Linguagem simples | A compra tinha camarão por peso e caixas de creme de leite, a regra leu as caixas como se fossem do camarão e recusou, e o agente perguntou de novo um preço já respondido. Corrigido no `3530dd0` | **Regras** |
| 09 | Valor sem origem | O agente disse "R$ 65,00 e 10 centavos", um valor certo, e a checagem leu dois valores. Corrigido no `3530dd0` | **Regras** |
| 13 | Não respondeu a 2ª mensagem | O login do Claude Code falhou na segunda mensagem, com um erro 401 | Infraestrutura |
| 15 | Tudo o que dependia da conversa | A conexão com o Hermes caiu na primeira mensagem | Infraestrutura |
| h7 | Perguntou de novo | Defeito conhecido do cenário, que é separado e não muda. O cenário 21 mede o que ele devia medir, e passou | Cenário |

Nenhuma checagem, pergunta ou cenário foi mudado para estas conversas passarem, e a nota continua 23 de 28.

**O que rodou depois do conserto.** A [bateria seguinte](../bateria-no-6228f06/LEIA-ME.md), no `6228f06`. Nela as conversas 09, 13 e 15 passaram. A
04 falhou em outra checagem, a que proíbe o camarão. Nela o agente ainda perguntou de novo o preço e o jeito de vender do camarão, por duas causas
parecidas que o `3530dd0` não cobre. Ficou como [limite conhecido](../../../docs/guardrails.md): custa uma pergunta a mais.

**O que ela não prova.** Que o agente piorou ou melhorou: foram 24 de 28 no `da5c1d3` e 23 de 28 aqui, com uma conversa por cenário. Os intervalos se
cruzam.

`report.md` é o relatório como o programa gerou. `conversas/` tem cada conversa em texto.
