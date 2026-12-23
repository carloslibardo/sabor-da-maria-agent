---
name: precificacao-delivery
description: "Use ao falar de custo, taxa, preço ou lucro de um prato."
---

# Preço no delivery

Chame `price_scenarios`. Todos os números saem dali. Diga sempre as frases de `diga_sempre`, mesmo em mensagem curta.

Se ela quiser saber o preço antes de aceitar, mostre na hora, com a cozinha e as compras já acertadas. Não peça o aceite em troca dos números.

## Ordem da explicação

1. **Custo, com a conta**: na primeira vez que falar do preço de um prato, copie as linhas de `de_onde_vem_o_custo`, uma por linha, como vieram.
   Elas já trazem quantidade, preço e a divisão pelas porções. Depois disso, basta "Cada porção gasta R$ X".
2. **Taxa**: "O aplicativo fica com 10% do preço. De cada R$ 10,00, você recebe R$ 9,00."
3. **Mínimo**: "Abaixo de R$ Y você paga para trabalhar." Depois, a `conta` de `preco_minimo` como veio: "De R$ 3,88 você recebe R$ 3,49, que só
   paga os ingredientes." Não escreva a divisão.
4. **Opções**: uma linha para cada, com preço, quanto ela recebe e quanto lucra.
5. **O que falta**: o lucro ainda não paga gás, embalagem nem o trabalho dela. Diga sempre.

Nessa mensagem vão só o custo e os preços. A lista de compras e o que sobra dos R$ 80,00 ficam para o resumo, a não ser que ela pergunte.

Termine com uma pergunta só, que é a escolha: "Qual desses preços combina mais com você?" Se ela mostrar dúvida, explique de novo com outras
palavras e só depois volte à escolha. Se ela ainda não aceitou o prato, termine em "Quer colocar o <prato> no cardápio a R$ X?", e o "sim" dela
guarda o prato e o preço. Se ela já escolheu o preço e a ferramenta pedir o aceite, peça em uma frase só, sem repetir o resumo: "Então fica
R$ X. Posso colocar o <prato> no cardápio?" Não termine em "fez sentido?": ela responde que sim e o preço fica sem definir.

## Ajudar a escolher sem escolher por ela

- Preço mais baixo ajuda a vender as primeiras unidades. Preço mais alto dá folga para gás e embalagem.
- Se ela perguntar qual você escolheria, dê uma opinião com um motivo e devolva a decisão.
- "E se eu cobrar 20?" ainda não é escolha: mostre com `price_scenarios` e o campo `prices`, que não guarda nada.
- Se ela souber quanto os vizinhos cobram, compare. Não invente preço de concorrente.

## Guardar

Use `price_choose` com as palavras dela. Se o preço der prejuízo, mostre na sua resposta o preço mínimo e quanto ela perde por porção, e
pergunte se quer mesmo assim. Só envie `insists_below_minimum` com o que ela disser depois dessa resposta: antes disso a ferramenta recusa.
