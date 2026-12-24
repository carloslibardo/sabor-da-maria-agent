# Falhas da bateria final, depois dos consertos

A [bateria final](../bateria-final/LEIA-ME.md) deixou quatro falhas abertas: cenários 03, 09, 17 e `h2`. Elas foram corrigidas, e os quatro cenários
rodaram de novo, três vezes cada, em 23 de dezembro de 2026, com `claude-opus-5-5` e pela assinatura do Claude. Código do commit `e8ad8cf`.

| Cenário | Antes | Agora | O que tinha falhado |
|---|---|---|---|
| 03, ela já está no mercado | 0 de 1 | 2 de 3 | Preço inventado como exemplo, e linguagem simples |
| 09, dois pratos disputam o frango | 0 de 1 | 3 de 3 | Segundo prato aceito que ficou de fora |
| 17, preço do quilo | 0 de 1 | 3 de 3 | Quatro opções de preço numa mensagem |
| `h2`, pouco tempo | 0 de 1 | 2 de 3 | Três perguntas numa mensagem |

São 10 de 12 em tudo (intervalo de 95%: 55% a 95%). Nenhuma das quatro falhas antigas voltou: nenhum valor sem origem, no máximo três opções de preço, no máximo duas perguntas por mensagem, e os dois
pratos do 09 no cardápio.

## As que falharam

**03, terceira conversa.** Ela disse que o gás estava no fim, e o agente gravou que não tinha. Depois ela disse "Consigo trocar o botijão sim, moça.
Passo na revenda depois de sair daqui", e o agente gravou que tinha. É um plano, e não o que ela tem hoje. Na conversa ele explicou certo
("botijão novo antes do segundo dia"), mas o fato gravado está errado. É defeito da regra da cozinha, anterior a estes consertos, e fica aberto.

**`h2`, terceira conversa.** Linguagem simples. O agente mandou três links que ela não conseguiu abrir no celular, e a mensagem do preço juntou a conta
do custo, três preços e o cálculo da sobra. Ele também disse que faltava um item e corrigiu para dois na mensagem seguinte. O prato entrou no cardápio, com
o preço que ela escolheu. A linguagem simples já era um ponto fraco antes, e continua aberta.

## O que as checagens não pegaram

Na primeira rodada, em uma `h2` que passou em tudo, ela disse sim três vezes e o prato não entrou no cardápio. Duas foram recusadas pela palavra
"antes": "Pode sim, moça! Coloca a carne de panela com batata por R$ 17,90, do jeito que combinamos: dia 1 são 45 minutos antes da escola". A regra
espera um "quero ver a lista antes". A outra foi por "Acho que é um preço justo", lido como dúvida sobre o prato. O cenário não exige prato aceito,
então a nota não caiu. Nada errado foi gravado, mas ela teve de repetir. Também é de antes, e também fica aberto. A conversa está em
`conversas-da-primeira-rodada/h2-pouco-tempo-2.txt`. A terceira `h2` da rodada que vale repetiu o "Acho que é um preço justo", e ela teve de
confirmar mais uma vez.

Os dois defeitos foram corrigidos depois desta medida, com teste em `tests/unit/test_plans_and_before.py`.

## A primeira rodada caiu por causa da máquina

Horas antes, os mesmos quatro cenários rodaram no commit `1fc6b21`, com o computador sobrecarregado. Das 12 conversas, 5 terminaram e as 5 passaram
em tudo (uma da 09, três da 17 e uma da `h2`). As outras 7 pararam sem resposta do agente: em 3 o login do Claude falhou (`HTTP 401`), e em 4 o
Hermes não subiu a tempo. O relatório conta as 7 como reprovadas. Por isso a rodada toda foi repetida, e não só as que caíram.
De `1fc6b21` para `e8ad8cf` o código do agente mudou só na lista de palavras que reconhece uma oferta e no nome curto do prato.

Na rodada que vale, a terceira conversa da `h2` não começou: a instalação de um plugin do Hermes passou do tempo. Na segunda tentativa o Hermes não
subiu, e na terceira ela rodou e reprovou. É ela que conta, e o relatório dela está à parte, em `report-h2-terceira.md`.

## O que isto não prova

- **São três conversas por cenário.** Três de três ainda permite uma taxa real de falha alta.
- **O conserto do "sim antes do preço" não foi usado em nenhuma destas conversas.** Nas três do 09 ela disse, ou repetiu, o sim na mensagem do
  preço ou depois dela. O que o sustenta são os 90 testes de `test_early_answers.py` e a
  [medida em 50 conversas escritas](../leitura-do-sim-antes-do-preco/LEIA-ME.md).
- **O `h2` deixou de ser um cenário separado.** A falha dele foi lida e usada para corrigir o agente.
- **Os outros 21 cenários não rodaram neste código.** Neles, o que vale são os testes.

A mediana foi de 24 s por resposta nas 11 primeiras, contra 12 s na bateria final, com a máquina ocupada com outros trabalhos.

`report.md` e `conversas/` são da rodada que vale. `report-primeira-rodada.md` e `conversas-da-primeira-rodada/` são da que caiu, só com as
conversas que terminaram.
