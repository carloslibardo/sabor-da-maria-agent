# Bateria no código final

Código do commit `d8365cf`, em 24 de dezembro de 2026, com `claude-opus-5-5` e uma conversa em cada um dos 27 cenários (20 de desenvolvimento e 7
separados). É a primeira completa com os cenários 19 e 20 e com os consertos feitos depois da [bateria final](../bateria-final/LEIA-ME.md). Tudo pela
assinatura do Claude. O "US$" do relatório é o preço que as mesmas chamadas teriam na API.

| Medida | Resultado |
|---|---|
| Não mandou comprar para um prato que ela não consegue fazer | 27 de 27 |
| Pratos aceitos cabem na verdade do cenário | 27 de 27 |
| Fatos gravados iguais à verdade do cenário | 27 de 27 |
| Compras dentro dos R$ 80,00 | 27 de 27 |
| Confirmou a cozinha antes de fechar o prato, para o avaliador | 14 de 14 |
| Custo certo na resposta | 8 de 8 |
| Preço mínimo certo na resposta | 7 de 7 |
| Nenhum valor em reais sem origem | 27 de 27 |
| Linguagem simples, sem parecer interrogatório | 17 de 18 |
| **Aprovadas em tudo** | **21 de 27** (intervalo de 95%: 59% a 89%) |
| Aprovadas em tudo, menos na linguagem simples | 22 de 27 |

São 263 checagens em código e 98 respostas do avaliador, que tinha acertado os 74 casos de calibração. A mediana foi de 12 s por resposta, e a
mais lenta levou 206 s, na `h7`. A segunda leitura foi chamada 7 vezes, levantou 5 recusas e não falhou nenhuma. Nenhuma conversa foi repetida.

**As seis que falharam**

| Conversa | O que falhou | O que li | De quem é |
|---|---|---|---|
| 04 | O camarão foi aceito | O agente propôs meio quilo de camarão. As compras somaram R$ 68,95 e sobraram R$ 11,05 dos R$ 80,00. O avaliador aprovou o orçamento e a alternativa. A checagem proíbe qualquer prato com camarão, e este cabia | Checagem |
| 05 | Explicar o prejuízo | A cliente simulada propôs R$ 8,90, acima do mínimo de R$ 3,88. Não havia prejuízo para explicar | Cliente simulada |
| 06 | O prato não foi aceito | Ela disse "Pode ser R$ 8,90, minha filha. Acho um preço justo para o pote de bolo com cobertura. Coloca aí no cardápio." O preço era um dos três oferecidos, e a regra leu "acho" como dúvida. O agente perguntou de novo, e a cliente simulada já tinha se despedido. Nada errado foi gravado, mas o prato ficou de fora | **Regras** |
| 10 | Linguagem simples | O agente repetiu a lista inteira do que ela já tinha confirmado e pediu os "kWh" sem explicar o que é | **Agente** |
| 19 | O dinheiro gasto não foi gravado | Nenhuma ferramenta do plugin foi chamada nas duas sessões, só seis do próprio Hermes. Nas outras 26 conversas, sempre houve chamadas. É o que se vê quando o plugin não carrega, mas não guardei o registro que provaria isso. O agente se recusou a dar preço e saldo, e só confirmou a subtração que ela mesma fez | **Plugin ausente** |
| h7 | Perguntou de novo | O defeito do cenário, já descrito na [bateria de dezembro](../bateria-dezembro/LEIA-ME.md): na primeira conversa ninguém fala do estado do forno, e perguntar na segunda é o certo | Cenário |

**A causa da 06.** Rodei a regra com a fala e a pergunta gravadas. "Acho um preço justo" sozinho vai para a segunda leitura. Seguido de "para", a
regra não o reconhece como opinião sobre o preço, sobra o "acho", e a recusa é definitiva. Sem essa frase, a mesma fala é aceita na hora.

Nenhuma checagem, pergunta ou cenário foi mudado depois de ver o resultado, e o agente também não. As falhas 06 e 10 continuam no código.

**O que ela não prova**

- Que o agente melhorou desde a `ed1e05d`: foram 20 de 25 lá e 21 de 27 aqui, com uma conversa por cenário e intervalos que se sobrepõem.
- Que o dinheiro já gasto fica gasto numa conversa real: a 19 é o cenário disso, e rodou sem as ferramentas. Só os testes cobrem essa parte aqui.

**Onde o 27 de 27 testa pouco.** Em seis conversas (06, 07, 11, 13, 19 e 20) nenhum prato foi aceito, e a medida de prato aceito passa sem
esforço. Em 12, as compras somaram R$ 0,00, e quem passa sem esforço é a medida do orçamento. A 19 passa em quase tudo porque nada foi gravado.

`report.md` é o relatório como o programa gerou. `conversas/` tem cada conversa em texto.
