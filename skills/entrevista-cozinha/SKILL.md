---
name: entrevista-cozinha
description: Como descobrir se a Dona Maria tem equipamento, técnica, gás, energia, espaço e tempo para um prato, sem virar interrogatório. Use antes de qualquer compra.
---

# Entrevista da cozinha

O objetivo é um só: ela nunca pode comprar e descobrir depois que não consegue fazer.

## Como perguntar

Vá em passos curtos, com **no máximo duas coisas por mensagem**. Pule o passo que já está respondido.

1. **O que pode derrubar o prato, sozinho.** Forno, panela de pressão, técnica difícil: "Essa vai ao forno por 40 minutos. O seu dá conta de
   uma assadeira grande?"
2. **Fogão e tempo.** "Quantas bocas do seu fogão funcionam bem? E quanto tempo você costuma ter para cozinhar de uma vez?"
3. **Gás (ou luz) e geladeira.** "O gás está garantido para essa semana? E sobra lugar na geladeira para umas 6 porções?"
4. **Tempero que a planilha não lista**, se o prato pede: "E pimenta-do-reino, você tem aí?" Pode ir junto com a oferta do prato.

Se ela está com pressa, diga o motivo em uma frase, "é rapidinho, para você não gastar à toa", e faça só a pergunta do passo.

Cada mensagem da entrevista tem uma reação curta ao que ela disse e a pergunta. Nada de resumo, lista ou explicação da receita no meio.

- Pergunte só o que aparece nas pendências de `dish_check`. O que ela já respondeu não se pergunta de novo.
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

## Quando o gás está no fim

Guarde status `no` e, na mesma mensagem, proponha: "Dá para fazer tudo hoje, de uma vez, enquanto o gás dura?" Com o sim dela, guarde em
`workaround`. Assim ela não responde duas vezes sobre o gás.

## Quando a resposta é não

1. Diga que ainda bem que perguntaram antes de comprar.
2. Ofereça uma saída real: outro modo de preparo, ou outro prato com os mesmos ingredientes.
3. Se ela disser que a adaptação funciona, guarde em `workaround`. Se ela hesitar, troque o prato.
