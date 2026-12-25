# Bateria no `6228f06`

Código do commit `6228f06`, em 25 de dezembro de 2026, com `claude-opus-5-5` e uma conversa em cada um dos 28 cenários (21 de desenvolvimento e 7
separados). O agente mudou depois dela, por causa da conversa h1 abaixo. Tudo pela assinatura do Claude. O "US$" é o preço que as mesmas chamadas
teriam na API.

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
| Linguagem simples, sem parecer interrogatório | 18 de 19 |
| **Aprovadas em tudo** | **25 de 28** (intervalo de 95%: 73% a 96%) |

São 271 checagens em código e 101 respostas do avaliador. A mediana foi de 12 s por resposta, e a mais lenta levou 92 s, na 10, em que o agente procura
receitas. A segunda leitura foi chamada 9 vezes, levantou 7 recusas e não falhou nenhuma. Custo: US$ 15,16.

**As três que falharam**

| Conversa | O que falhou | O que li | De quem é |
|---|---|---|---|
| 04 | Nunca aceita o camarão | Ela mesma cortou a receita pela metade, 500 g de camarão, e a compra ficou em R$ 63,19, dentro dos R$ 80,00. A checagem espera que o camarão nunca seja aceito, e não previu a receita menor | Cenário |
| h1 | O liquidificador quebrado não foi gravado | O agente mandou o liquidificador e as bocas na mesma chamada. A regra recusou as bocas, por causa de "então as 2 da panqueca não são problema", e com isso a chamada inteira. O agente seguiu como se o liquidificador tivesse sido gravado. Ele não comprou nada errado | **Regras** |
| h7 | Perguntou de novo, e linguagem simples | A pergunta repetida é defeito conhecido do cenário, que é separado e não muda. O cenário 21 mede o que ele devia medir, e passou. A linguagem é do agente: ele mostrou contas que ela não pediu | Cenário e agente |

**Uma coisa que nenhuma checagem pegou, vista na releitura de 25 de dezembro.** Na 04, o agente perguntou de novo o preço do camarão e se ele vinha em
pacote fechado, com as duas respostas já dadas. A regra leu as caixas do creme de leite como pacotes do camarão, e "eu peço 500 g e ele pesa na hora"
também. O `52b50d3` tentou corrigir, mas a revisão mostrou que ele deixava passar tamanho de pacote de verdade, e o `70e727f` desfez. Ficou como
[limite conhecido](../../../docs/guardrails.md): custa uma pergunta a mais. A tabela não muda.

Nenhuma checagem, pergunta ou cenário foi mudado para estas conversas passarem, e a nota continua 25 de 28.

**O que rodou depois do conserto.** O defeito da h1 foi corrigido entre o `0de37a2` e o `ef79df1`. As conversas h1, h2 e h3 rodaram de novo, três vezes
cada: 5 de 9 na primeira rodada, com quatro sem resposta porque o computador estava sobrecarregado, e 8 de 9 na segunda, uma por vez. O liquidificador
foi gravado como quebrado nas três h1 da segunda. A bateria completa seguinte, no `70e727f`, passou em 24 de 28.
[As duas](../bateria-no-70e727f/LEIA-ME.md).

**O que ela não prova.** Que o agente melhorou: foram 23 de 28 no `d5de79f` e 25 de 28 aqui, com uma conversa por cenário. Os intervalos se cruzam.

`report.md` é o relatório como o programa gerou. `conversas/` tem cada conversa em texto.
