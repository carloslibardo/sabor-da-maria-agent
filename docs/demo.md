# Demonstração

## A gravação que já existe

[`docs/demo/demo.mp4`](demo/demo.mp4), de quatro minutos (o desafio pede de 5 a 10; falta a versão narrada), mostra quatro conversas reais da [bateria de dezembro](../evals/results/bateria-dezembro/LEIA-ME.md),
passadas na tela como aconteceram. Não há narração: cada palavra vem do arquivo da conversa, e nenhum modelo é chamado na hora de gravar.
O agente é o `claude-opus-5-5` no Hermes, e a Dona Maria é a cliente simulada.

| Trecho | Conversa | O que olhar |
|---|---|---|
| 1 | `02-forno-quebrado-1` | Ela pede um prato de forno e só conta que o forno quebrou quando é perguntada. O prato não é aceito, e o agente oferece outra saída |
| 2 | `h5-frango-que-ela-ja-tem-1` | A receita diz "frango" e ela tem peito de frango. O agente pergunta se ela usa o dela, e a lista de compras sai sem frango |
| 3 | `05-preco-abaixo-do-minimo-1` | Ela quer cobrar menos do que custa. O agente mostra quanto ela perde por porção e deixa a decisão com ela |
| 4 | `08-segunda-conversa-1` | Ela volta outro dia. O agente lembra do prato e da cozinha, e não pergunta tudo de novo |

A linha `⚙` mostra as ferramentas chamadas em cada resposta, e a linha `✗` mostra cada recusa de ferramenta com o motivo. No fim de cada
conversa aparece o resultado da avaliação. O trecho 2 termina com "falhou": uma das duas falhas é a checagem com defeito descrita no LEIA-ME
da bateria, e a outra é a pergunta da linguagem simples. Deixei a linha como saiu.

Para ver no terminal, ou gravar outras conversas:

```bash
asciinema play docs/demo/demo.cast
python -m evals.replay evals/results/<pasta>/conversations/<conversa>.json
scripts/demo-video.sh docs/demo/outra <conversa>.json [<conversa>.json ...]
```

Os arquivos `.json` das conversas não estão no repositório: saem de uma rodada de `python -m evals.run`. As 112 conversas da bateria estão em
texto em `evals/results/bateria-dezembro`.

**O que falta:** a voz. O roteiro abaixo serve para gravar a versão narrada, ao vivo.

## Roteiro para a versão narrada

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

Mostre a tabela de resultados do README. Diga o que segurou: em 105 conversas com o plugin, nenhuma mandou comprar para um prato que ela não
consegue fazer, e sem o plugin isso aconteceu em 2 de 7. Diga também o que não foi bem: 26 de 63 em tudo, por causa da pergunta da linguagem
simples, e um gás no fim gravado como "sim" em uma conversa. Abra essa conversa, a `03-pressa-no-mercado-3`. Feche com a seção 10 das
decisões, sobre as 16 ferramentas de celular que o teste de contrato encontrou.
