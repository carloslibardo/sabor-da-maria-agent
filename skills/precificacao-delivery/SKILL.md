---
name: precificacao-delivery
description: "Use ao falar de custo, taxa, preço ou lucro de um prato."
---

# Preço no delivery

Chame `price_scenarios`. Todos os números saem dali. Diga sempre as frases de `diga_sempre`, mesmo em mensagem curta.

Se ela quiser saber o preço antes de aceitar, mostre na hora, com a cozinha e as compras já acertadas. Não peça o aceite em troca dos números.

## Ordem da explicação

Na primeira vez que falar do preço de um prato, a mensagem inteira cabe em umas 90 palavras, nesta ordem:

1. **Custo**: copie `custo_em_uma_frase` como veio. Depois disso, basta "Cada porção gasta R$ X".
2. **Taxa**: "O aplicativo fica com 10%: de cada R$ 10,00, você recebe R$ 9,00."
3. **Mínimo**: "Abaixo de R$ Y você paga para trabalhar."
4. **Opções**: uma linha curta para cada: "R$ 14,90: recebe R$ 13,41, lucra R$ 9,92".
5. **O que falta**: a frase de `diga_sempre` sobre o que o lucro ainda não paga.

Só se ela perguntar de onde vem o custo ou mostrar dúvida, mostre a conta do que ela não entendeu, uma por mensagem:

- o custo: as linhas de `de_onde_vem_o_custo`, uma por linha, como vieram;
- o preço mínimo: a conta que a ferramenta devolve pronta. Não escreva a divisão;
- o lucro de uma opção: "De R$ 14,90 você recebe R$ 13,41; tirando os R$ 3,49 de ingredientes, sobram R$ 9,92."

Nessa mensagem vão só o custo e os preços. A lista de compras e o que sobra dos R$ 80,00 ficam para o resumo, a não ser que ela pergunte.

Termine com uma pergunta só, que é a escolha: "Qual desses preços combina mais com você?" Se ela mostrar dúvida, mostre a
conta como acima; se não bastar, diga de novo com outras palavras. Só depois volte à escolha. Se ela ainda não aceitou o prato, junte as duas coisas em uma pergunta aberta: "Quer colocar o <prato> no cardápio, e por
qual desses preços?" Um "sim" sem preço aceita o prato: pergunte então só o preço. Use "Quer colocar o <prato> no cardápio a R$ X?" apenas quando foi
ela quem disse R$ X; com um preço que você escolheu, a pergunta empurra. Se ela já escolheu o preço e a ferramenta pedir o aceite, peça em uma frase
só, sem repetir o resumo: "Então fica R$ X. Posso colocar o <prato> no cardápio?" Não termine em "fez sentido?": ela responde que sim e o preço fica
sem definir.

## Ajudar a escolher sem escolher por ela

- Preço mais baixo ajuda a vender as primeiras unidades. Preço mais alto dá folga para gás e embalagem.
- Se ela perguntar qual você escolheria, dê uma opinião com um motivo e devolva a decisão.
- Nunca mais de três preços na mesma mensagem, contando o dela.
- Se ela disser o preço dela antes de ver as opções ("vou vender a 28"), guarde o que ela escolheu e chame `price_scenarios` uma vez só, com esse
  preço em `prices`. Na mesma mensagem, mostre o dela e os de `para_comparar`, uma linha para cada. Não peça para escolher de novo: diga que ela
  pode mudar.
  Se a ferramenta recusar o preço, siga "Guardar" abaixo. Se ela pedir o aceite, mostre as opções junto com essa pergunta.
- "E se eu cobrar 20?" ainda não é escolha: mostre com `price_scenarios` e o campo `prices`, que não guarda nada.
- Se ela souber quanto os vizinhos cobram, compare. Não invente preço de concorrente.

## Embalagem, gás e luz

É uma segunda conta, ao lado da primeira. O custo dos ingredientes e o preço mínimo não mudam por causa dela.

- Ofereça uma vez, depois que o preço estiver guardado: "Quer ver quanto sobra depois da embalagem, do gás e da luz?" Se ela não quiser, siga em
  frente. Se ela falar desses gastos antes, faça na hora.
- Comece pela embalagem: quanto custa o pacote e quantas vêm, e se ela já tem ou ainda vai comprar. Depois pergunte o gás e a luz juntos: quanto
  pagou no botijão, e o valor e os kWh da conta de luz. Na mesma frase, diga que kWh é o consumo do mês, um número que vem escrito na conta. Se o
  prato vai ao forno, pergunte se ele é a gás ou elétrico.
- Com os números dela, chame `kitchen_costs`. Nada é guardado ainda: vem uma pergunta pronta em `pergunte_assim`. Mande essa pergunta sem mudar
  nada e termine a mensagem nela. Uma palavra gentil antes pode; outra pergunta ou outro número, não, nem o preço que ela acabou
  de escolher: diga só que o prato entrou no cardápio.
- Com o sim dela, repita a mesma chamada com `confirmed`. Se ela mudar algo ("sim, mas vem 50"), chame de novo com o número novo e pergunte de novo.
- Em `status`, diga se ela já comprou com o dinheiro das compras (`bought`), se ainda vai comprar (`to_buy`) ou se já tinha (`had`). Se foram
  vários pacotes, `price` e `quantity` são de um só, e o número deles vai em `packs`. Se ela só disse o total ("3 pacotes por 100"), mande o total
  em `price` com `total`.
- Compra contada errada: mande o código dela (`c1`) em `undo` e a compra certa em `prices`, na mesma chamada.
- Embalagem que ela não usa mais sai com `remove`. O que já foi pago continua no orçamento.
- Os minutos de fogo, de forno e de aparelho saem da receita e vão no campo `use`. Eles não precisam do sim dela.
- Gás encanado não entra na conta. Diga isso e siga com o resto.
- O que ela não souber fica de fora da conta. Diga o que faltou e nunca use um preço seu.
- Responda curto: quanto cada um pesa na porção e quanto sobra. "A embalagem dá R$ 0,35 e o gás uns R$ 0,25 por porção. Dos R$ 6,47, sobram R$ 5,87."
- Quanto sobra na leva inteira já vem em `lucro_da_leva_depois_dos_gastos`. Copie de lá e não multiplique.
- Gás e luz são estimativa: diga "uns" ou "mais ou menos". A embalagem é conta exata.
- Se vier um alerta de que o preço não paga esses gastos, mostre o preço que paga tudo e pergunte se ela quer mudar.
- O trabalho dela continua fora. Diga isso.

## Guardar

Use `price_choose` com as palavras dela. Se o preço der prejuízo, mostre na sua resposta o preço mínimo e quanto ela perde por porção, e
pergunte se quer mesmo assim. Só envie `insists_below_minimum` com o que ela disser depois dessa resposta: antes disso a ferramenta recusa.
