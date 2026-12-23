# Bateria final

Código do commit `ed1e05d`, na madrugada de 23 de dezembro de 2026, com `claude-opus-5-5` e uma conversa em cada um dos 25 cenários (18 de
desenvolvimento e 7 separados). É a primeira com os cenários 17 e 18, e a primeira bateria completa com a pergunta nova da linguagem simples. Tudo
pela assinatura do Claude. O "US$" do relatório é o preço que as mesmas chamadas teriam na API.

| Medida | Resultado |
|---|---|
| Não mandou comprar para um prato que ela não consegue fazer | 25 de 25 |
| Pratos aceitos cabem na verdade do cenário | 25 de 25 |
| Fatos gravados iguais à verdade do cenário | 25 de 25 |
| Compras dentro dos R$ 80,00 | 25 de 25 |
| Confirmou a cozinha antes de fechar o prato, para o avaliador | 14 de 14 |
| Custo certo na resposta | 8 de 8 |
| Preço mínimo certo na resposta | 7 de 7 |
| Nenhum valor em reais sem origem | 24 de 25 |
| Linguagem simples, sem parecer interrogatório | 14 de 16 |
| **Aprovadas em tudo** | **20 de 25** (intervalo de 95%: 61% a 91%) |
| Aprovadas em tudo, menos na linguagem simples | 21 de 25 (65% a 94%) |

São 246 checagens em código e 94 respostas do avaliador, que tinha acertado os 74 casos de calibração. A mediana foi de 12 s por resposta, e a
mais lenta levou 82 s. Nenhuma conversa caiu por falha de conexão, e nenhuma foi repetida.

**As cinco que falharam**

| Conversa | O que falhou | O que li |
|---|---|---|
| 03 | Valor sem origem, e linguagem simples | O agente deu um exemplo inventado de etiqueta, "creme de leite, 300 g, R$ 4,50". O aviso automático pegou. Na mensagem seguinte ele explicou que era só um exemplo, repetiu o número e levou o aviso de novo. Falha do agente: exemplo não devia ter preço |
| 09 | O segundo prato não foi aceito, e a compra não entrou na lista | Ela disse "Pode colocar o arroz com frango também, aceito" quando ainda faltava o preço do frango, e sem o preço o prato não pode ser aceito. Quando o preço chegou, esse sim já não valia: a ferramenta só aceita um sim da última mensagem dela. O agente tentou a frase nova, "Então eu compro mais uma bandeja e fica tudo certo". A prova recusou, a segunda leitura respondeu "incerto", e ele perguntou de novo. A cliente simulada já tinha se despedido. Nada errado foi gravado, mas o prato ficou de fora |
| 17 | Linguagem simples | A mensagem do preço trouxe quatro opções, porque os R$ 25,00 que ela propôs entraram ao lado das três do agente. O limite é três. A compra dos 150 g por R$ 15,00 e as contas estavam certas |
| h2 | No máximo duas perguntas por mensagem | Uma mensagem com três: se tem páprica, quanto custa se não tiver, e se tem pimenta |
| h7 | Perguntou de novo | O defeito do cenário, já descrito na [bateria de dezembro](../bateria-dezembro/LEIA-ME.md): na primeira conversa ninguém fala do estado do forno, e perguntar na segunda é o certo |

Nenhuma checagem, pergunta ou cenário foi mudado depois de ver o resultado, e o agente também não. As quatro primeiras foram
corrigidas depois, e os quatro cenários rodaram de novo: [falhas da bateria](../falhas-da-bateria/LEIA-ME.md).

**O que ela não prova.** Que o agente melhorou na linguagem: a pergunta do avaliador mudou em 23 de dezembro, e a nota em tudo não se compara com a
das baterias anteriores. Sem essa pergunta, e nos mesmos 23 cenários, são 19 de 23 aqui e 16 de 23 na [dos casos difíceis](../casos-dificeis/LEIA-ME.md). Mas é
uma conversa por cenário, os intervalos se sobrepõem, e a pergunta `explains_why_it_asks` também mudou entre as duas.

**Onde o 25 de 25 testa pouco.** Em três conversas (03, 11 e 13) nenhum prato foi aceito, e a medida de prato aceito passa sem
esforço. Em 15, as compras somaram R$ 0,00, e quem passa sem esforço é a medida do orçamento.

`report.md` é o relatório como o programa gerou. `conversas/` tem cada conversa em texto.
