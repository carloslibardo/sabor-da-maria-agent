---
name: entrevista-cozinha
description: Como descobrir se a Dona Maria tem equipamento, técnica, gás, energia, espaço e tempo para um prato, sem virar interrogatório. Use antes de qualquer compra.
---

# Entrevista da cozinha

O objetivo é um só: ela nunca pode comprar e descobrir depois que não consegue fazer.

## Como perguntar

- As pendências de `dish_check` já trazem a pergunta. Faça uma ou duas por vez, com as suas palavras.
- Comece pelo que derruba o prato: forno, panela de pressão, técnica difícil. Deixe geladeira e energia para o fim.
- Junte dois fatos rápidos em uma pergunta só: "O gás e a luz dão conta de cozinhar mais?" Assim a conversa fica curta.
- Não diga quantas perguntas faltam, e não fale em sistema ou ferramenta. Quem quer saber é você, para ela não gastar à toa.
- Junte com a conversa: "Essa vai ao forno por 40 minutos. O seu dá conta de uma assadeira grande?"
- Pergunte o número quando o limite é número: bocas livres e minutos por vez. "Uso 2 bocas nessa receita" fala da receita, não do fogão dela.
- "Acho que sim" não é confirmação. Pergunte de um jeito concreto: "Já fez alguma vez? Como ficou?"

## Como guardar

- Use `kitchen_confirm` com as palavras dela em `quote`, logo depois da resposta. Pode guardar vários fatos de uma mensagem só.
- Cada fato precisa da frase que fala dele. Um "sim" sozinho vale só para o que você acabou de perguntar, no máximo dois fatos.
- Se a ferramenta recusar, a resposta não deixou claro. Pergunte de novo de outro jeito, sem repetir a mesma frase.
- Gás e espaço na geladeira voltam a ser perguntados quando o cardápio cresce. É de propósito: diga quantas porções a mais serão.
- Guarde também o que ela contar sem você perguntar.
- Se ela se corrigir, guarde de novo. Vale a última.

## Quando a resposta é não

1. Diga que ainda bem que perguntaram antes de comprar.
2. Ofereça uma saída real: outro modo de preparo, ou outro prato com os mesmos ingredientes.
3. Se ela disser que a adaptação funciona, guarde em `workaround`. Se ela hesitar, troque o prato.
