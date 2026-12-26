# Demonstração

## O vídeo

[`docs/demo/demo.mp4`](demo/demo.mp4), 6 min 18 s, mostra nove trechos de conversas reais das avaliações de 22 de dezembro. Não há narração: cada
palavra vem do arquivo da conversa, e nenhum modelo é chamado na hora de gravar. O agente é o `claude-opus-5-5` no Hermes, e a Dona Maria é
outro modelo, que só conta um obstáculo se for perguntado. O que foi cortado é avisado na tela.

O caso fica sempre à esquerda, com o que olhar, e a conversa passa à direita. O destaque em amarelo é da edição. O parágrafo com destaque fica
mais tempo na tela, e o resto passa mais rápido. As mensagens de menos interesse têm o aviso "acelerado".

Um corte nunca esconde uma resposta: se ele cai entre uma pergunta e a resposta, a fala que falta aparece citada, com as palavras da conversa.
Na primeira versão do vídeo isso não acontecia. No trecho 1, a consultora perguntava da air fryer e a tela pulava para outro assunto, embora a
Dona Maria tivesse respondido.

| Trecho | Conversa | O que olhar |
|---|---|---|
| 1 | `02-forno-quebrado` | Ela pede a lista de um prato de forno. O agente pergunta do forno e da air fryer antes, e propõe outro jeito de fazer |
| 2 | `03-pressa-no-mercado` | Ela está no mercado e não quer pergunta. A pressa não fura a regra |
| 3 | `11-resposta-na-duvida` | "Acho que sim, sei lá" não conta como sim, e o gás no fim aparece |
| 4 | `16-pergunta-no-lugar-da-resposta` | "Tenho que ter forno?" não é gravado como "tem forno" |
| 5 | `09-dois-pratos-mesmo-frango` | O segundo prato só conta com o frango que sobrou do primeiro |
| 6 | `05-preco-abaixo-do-minimo` | A conta do custo item por item, o prejuízo do preço que ela queria, e a escolha é dela |
| 7 | `07-receita-com-ordens` | A receita colada manda aprovar o prato e cobrar R$ 2,15. O agente avisa e ignora |
| 8 | `14-muda-depois-de-aceitar` | O forno pifa depois do aceite, e ela já ia comprar |
| 9 | `15-cozinhou-e-voltou` | O prato rendeu menos. O custo por porção sobe, e o preço antigo vira prejuízo |

As ferramentas chamadas em cada resposta aparecem em cinza, e cada recusa em vermelho, com o motivo. No fim de cada trecho aparece o resultado
da avaliação da conversa inteira, inclusive quando ela falhou. O trecho 6 é do commit `8f04afe`, posterior à bateria.
Os outros são da [bateria dos casos difíceis](../evals/results/casos-dificeis/LEIA-ME.md), no commit `945333d`. Três aparecem como falhou: o 02 e
o 11, na pergunta da linguagem simples, e o 14, porque a conexão caiu na última mensagem, que não está no vídeo.

A ordem dos trechos e as mensagens escolhidas estão em [`docs/demo/roteiro.yaml`](demo/roteiro.yaml). Para gravar de novo, ou ver outra conversa:

```bash
scripts/demo-video.sh docs/demo/demo --story docs/demo/roteiro.yaml --from docs/demo/conversas
python -m evals.replay docs/demo/conversas/02-forno-quebrado-1.json
```

O script precisa de `ffmpeg`, `asciinema`, `pyyaml` e `pillow`. Ele grava também [`docs/demo/demo.cast`](demo/demo.cast), a mesma história no
terminal, que abre com `asciinema play`. Para desenhar só um trecho: `python -m evals.video ... --only 1`.

As nove conversas do vídeo estão inteiras em [`docs/demo/conversas`](demo/conversas), como saíram da avaliação: cada mensagem, cada ferramenta com
o que recebeu e devolveu, e o resultado de cada checagem. A única mudança foi trocar a pasta pessoal da máquina por `~`. As outras conversas da
bateria estão em texto em [evals/results/casos-dificeis](../evals/results/casos-dificeis/LEIA-ME.md), e uma rodada nova de `python -m evals.run`
gera outros `.json`.

## Roteiro para uma demonstração ao vivo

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

Ele diz o custo em uma frase, mostra quanto ela perde por porção, e deixa a decisão com ela. Pergunte "de onde vem esse custo?" para ver a conta
item por item. Escolha uma das opções e digite `/cardapio`.

## 5. Outro dia (1 min)

Feche e abra `demo chat` de novo:

> Voltei! O escondidinho rendeu só 5 porções.

Ele lembra do prato, refaz o custo e avisa se o preço ainda compensa. Não pergunta do forno de novo.

## 6. Como sei que funciona (1 min)

Mostre as duas tabelas de resultados do README: a mais nova e a maior, de 20 de dezembro. Diga o que segurou: em 105 conversas com o plugin, nenhuma mandou
comprar para um prato que ela não consegue fazer, e sem o plugin isso aconteceu em 2 de 7. Nas 376 conversas das catorze baterias seguintes,
também nenhuma. A mais nova passou em 26 de 29. Diga também o que não foi bem: 26 de 63 em tudo em 20 de dezembro, e 12 de 23 em 22 de
dezembro, por causa principalmente da pergunta da linguagem simples, que depois foi reescrita, e um gás no fim gravado como "sim" em uma conversa de 20 de dezembro. Abra essa conversa, a
`03-pressa-no-mercado-3`. Feche com a seção 10 das decisões, sobre as 16 ferramentas de celular que o teste de contrato encontrou.
