# A pergunta da linguagem simples, reescrita

Medido em 23 de dezembro, com o avaliador `claude-sonnet-5-5`. Nenhuma conversa nova: só o avaliador rodou.

**Por que mudou.** A pergunta antiga reprovava duas perguntas na mesma mensagem e os três preços em lista. As duas coisas são decisões do
projeto: a regra permite mais de uma pergunta, e o desafio pede de 2 a 3 preços. O avaliador media outra coisa. A pergunta nova diz o que está certo e o
que reprova: termo técnico sem explicação, tabela com colunas, quatro ou mais perguntas de uma vez, e contas emendadas que ela não pediu.

| O que foi medido | Resultado |
|---|---|
| Calibração, com sete casos novos de fronteira | 70 de 70, dez deles desta pergunta |
| As 14 conversas da bateria `0faa0b8` (boas práticas) que têm a pergunta, julgadas de novo | 14 de 14. Com a pergunta antiga, 3 de 14 |
| As mesmas conversas com **uma** mensagem ruim plantada no meio: tabela, formulário, termo técnico ou contas emendadas | Reprovou 12 de 12 |

A última linha existe porque um salto de 3 para 14 também aconteceria com um avaliador frouxo.

**Duas ou três perguntas.** A regra do agente é no máximo duas por mensagem, e quem conta é o código (`at_most_two_questions`). O avaliador tolera
três de propósito: ele julga se a mensagem é fácil de ler. O cenário separado `h7` não tem essa checagem em código, e por estar congelado ficou assim.

**O que isto não prova.** A bateria mais nova, `945333d`, não foi julgada de novo: nela, a pergunta antiga aprovou 6 de 14. Os casos e a pergunta são do autor do agente, que já conhecia as conversas. As notas das baterias antigas continuam como
foram medidas, com a pergunta antiga, e não se comparam com as novas nessa pergunta.

**Outra pergunta também mudou.** `explains_why_it_asks` acertava o caso `why-gives-up` às 23h50 do dia 22 e errou 11 de 11 vezes depois da meia-noite,
com o texto igual. A calibração barrou o avaliador, que é o papel dela. A pergunta agora diz que mandar comprar antes da resposta é desistir. Com isso,
acertou os três casos dela em 15 de 15.

`julgadas-de-novo.json` traz, por conversa: nota antiga, resposta nova, motivo e trecho.
