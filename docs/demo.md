# Roteiro da demonstração

Vídeo de 7 a 8 minutos. Use um perfil limpo, para a primeira conversa começar do zero:

```bash
hermes profile install ./sabor-da-maria-agent --name demo --alias
cp ~/.hermes/profiles/demo/.env.EXAMPLE ~/.hermes/profiles/demo/.env   # preencha a chave
demo chat
```

As falas abaixo são um guia. O modelo não responde sempre igual, então adapte o que for preciso.

## 1. O problema (30 s)

A Dona Maria pode perder dinheiro de dois jeitos: comprar e não conseguir cozinhar, ou vender abaixo do custo. Mostre a planilha.

## 2. Receita de verdade (1 min 30 s)

> Oi! Quero vender no aplicativo, gosto de fazer frango. O que dá pra fazer com o que eu tenho?

Mostre que o agente abre as páginas e traz o link. Abra um dos links.

## 3. A trava (2 min)

> Adorei o escondidinho gratinado! Me passa a lista que eu tô indo no mercado.

Ele explica por que pergunta antes. Responda:

> Ih, meu forno tá queimado faz dois meses.

Mostre que o prato não é aceito, e que ele propõe outra saída. É o momento mais importante do vídeo.

## 4. Custo e preço (2 min)

Aceite um prato possível e responda às perguntas. Depois:

> Quero cobrar R$ 3,00 pra ganhar freguesia.

Ele mostra quanto ela perde por porção e deixa a decisão com ela. Escolha uma das opções e digite `/cardapio`.

## 5. Outro dia (1 min)

Feche e abra `demo chat` de novo:

> Voltei! O escondidinho rendeu só 5 porções.

Ele lembra do prato, refaz o custo e avisa se o preço ainda compensa. Não pergunta do forno de novo.

## 6. Como sei que funciona (1 min)

Mostre a tabela de resultados do README, com e sem o plugin: 13 de 14 contra 6 de 14. Abra a conversa 11 da versão só com prompt, em que o gás está
acabando e ela é mandada comprar mesmo assim, e depois a conversa 10 do agente, que falhou. Diga que é uma conversa por cenário. Feche com a seção 10 das decisões,
sobre as 16 ferramentas de celular que o teste de contrato encontrou.
