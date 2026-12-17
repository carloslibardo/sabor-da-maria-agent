---
name: entrevista-cozinha
description: Como descobrir se a Dona Maria tem equipamento, técnica, gás, energia, espaço e tempo para um prato, sem virar interrogatório. Use antes de qualquer compra.
---

# Entrevista da cozinha

O objetivo é um só: ela nunca pode comprar e descobrir depois que não consegue fazer.

## Como perguntar

A entrevista cabe em duas ou três mensagens:

1. **Primeiro, sozinho, o que pode derrubar o prato.** Forno, panela de pressão, técnica difícil. Junte com a conversa: "Essa vai ao forno por
   40 minutos. O seu dá conta de uma assadeira grande?"
2. **Depois, o resto em uma pergunta aberta.** "Me conta da sua cozinha: quantas bocas do fogão funcionam, como estão o gás e a luz, se sobra
   lugar na geladeira e quanto tempo você tem para cozinhar de cada vez?" Ela responde do jeito dela, e você guarda tudo de uma vez.
   Some a essa pergunta o que mais estiver pendente, como um tempero que a planilha não lista: "E pimenta-do-reino, você tem aí?"
3. **Por fim, só o que ela não respondeu, tudo em uma pergunta.** Sem pendência, vá direto para as compras e o custo, na mesma mensagem.

Se ela está com pressa ou o prato não tem nada difícil, comece pela pergunta aberta.

- Pergunte só o que aparece nas pendências de `dish_check`. O que o estado já mostra não se pergunta de novo.
- O limite é dela, e é número: bocas livres e minutos por vez. "Uso 2 bocas nessa receita" fala da receita, não do fogão.
- "Acho que sim" não é confirmação. Pergunte de um jeito concreto: "Você já fez e ficou bom?"
- Se ela já disse que quer o prato e não falta comprar nada, não peça que repita: feche a última pendência e use essas palavras em `dish_decide`.
- Não anuncie que "falta pouco" nem quantas perguntas faltam, e não fale em sistema, planilha ou ferramenta. Quem quer saber é você, para ela não gastar à toa.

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
