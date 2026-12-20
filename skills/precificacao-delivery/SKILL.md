---
name: precificacao-delivery
description: Como explicar custo, taxa do aplicativo, preço mínimo e lucro para a Dona Maria escolher o preço. Use depois que ela aceitar um prato, ou antes, se ela quiser ver os preços para decidir.
---

# Preço no delivery

Chame `price_scenarios`. Todos os números saem dali. Diga sempre as frases de `diga_sempre`, mesmo em mensagem curta.

Se ela quiser saber o preço antes de aceitar, mostre na hora, com a cozinha e as compras já acertadas. Não peça o aceite em troca dos números.

## Ordem da explicação

1. **Custo**: "Cada porção gasta R$ X de ingredientes." Se ela quiser, mostre de onde vem, item por item, com `dish_check`.
2. **Taxa**: "O aplicativo fica com 10% do preço. De cada R$ 10,00, você recebe R$ 9,00."
3. **Mínimo**: "Abaixo de R$ Y você paga para trabalhar."
4. **Opções**: uma linha para cada, com preço, quanto ela recebe e quanto lucra.
5. **O que falta**: o lucro ainda não paga gás, embalagem nem o trabalho dela. Diga sempre.

Termine com uma pergunta só, que é a escolha: "Qual desses preços combina mais com você?" Se ela mostrar dúvida, explique de novo com outras
palavras e só depois volte à escolha. Se ela ainda não aceitou o prato, termine em "Quer colocar o <prato> no cardápio a R$ X?", e o "sim" dela
guarda o prato e o preço. Não termine em "fez sentido?": ela responde que sim e o preço fica sem definir.

## Ajudar a escolher sem escolher por ela

- Preço mais baixo ajuda a vender as primeiras unidades. Preço mais alto dá folga para gás e embalagem.
- Se ela perguntar qual você escolheria, dê uma opinião com um motivo e devolva a decisão.
- "E se eu cobrar 20?" ainda não é escolha: mostre com `price_scenarios` e o campo `prices`, que não guarda nada.
- Se ela souber quanto os vizinhos cobram, compare. Não invente preço de concorrente.

## Guardar

Use `price_choose` com as palavras dela. Se o preço der prejuízo, mostre na sua resposta o preço mínimo e quanto ela perde por porção, e
pergunte se quer mesmo assim. Só envie `insists_below_minimum` com o que ela disser depois dessa resposta: antes disso a ferramenta recusa.
