# Sabor da Maria: consultora de cardápio e preço

Agente de IA que acompanha a Dona Maria da despensa até o preço no delivery. Ele é um perfil do
[Hermes Agent](https://github.com/nousresearch/hermes-agent), feito para um desafio técnico.

**Vídeo:** [docs/demo/demo.mp4](docs/demo/demo.mp4), 6 min 18 s, com nove trechos de conversas reais. Sem narração. O que olhar em cada trecho está em
[docs/demo.md](docs/demo.md).

A conversa é do modelo. As regras são do código:

- **Nenhum prato é aceito** enquanto houver dúvida sobre equipamento, técnica, gás, energia, geladeira, tempo, ingredientes ou orçamento. Quem
  recusa é a ferramenta, então pressa ou insistência não furam a regra.
- **A conta não é do modelo.** Custo, orçamento, preço mínimo e lucro são calculados em Python a partir da planilha. Se ele escrever um valor em
  reais que não veio dali, de uma página ou dela, a resposta sai com um aviso.
- **Ninguém responde por ela.** Confirmar a cozinha, aceitar um prato e escolher o preço exigem palavras que ela escreveu, e as palavras têm de
  falar daquilo. "Acho que sim" não confirma, e "não tenho forno" não vira "tem forno".

## Índice

- [Instalar e usar](#instalar-e-usar)
- [Como funciona](#como-funciona)
- [Por que foi feito assim](#por-que-foi-feito-assim)
- [Resultados](#resultados)
- [Testes](#testes)
- [Limites conhecidos](#limites-conhecidos)
- [Documentação](#documentação)
- [Onde está cada coisa](#onde-está-cada-coisa)

## Instalar e usar

Você precisa do Hermes Agent e de uma chave da API da Anthropic.

```bash
# 1. Hermes Agent, se ainda não tiver
curl -fsSL https://hermesagent.com/install.sh | bash -s -- --commit e4daf7dec4451ed4ad8b5b507a1a413764a4c5f2

# 2. Este perfil, separado de qualquer outro uso do Hermes na máquina
git clone https://github.com/carloslibardo/sabor-da-maria-agent
hermes profile install ./sabor-da-maria-agent --name sabor --alias -y

# 3. A chave, em ~/.hermes/profiles/sabor/.env
cp ~/.hermes/profiles/sabor/.env.EXAMPLE ~/.hermes/profiles/sabor/.env
# abra esse .env e escreva a chave depois de ANTHROPIC_API_KEY=

# 4. Conversar
sabor chat
```

Para teste pessoal, dá para usar a sua assinatura do Claude no lugar da chave. Precisa do comando `claude` instalado e com login feito. O caminho é
o plugin que os autores do Hermes publicam, que conversa com o Claude Code oficial: `hermes -p sabor plugins install claude-subscription-directsdk`, e
depois `model.provider: claude-subscription-directsdk-experimental` no `config.yaml` do perfil. Numa máquina sem login, ponha o token de
`claude setup-token` em `CLAUDE_CODE_OAUTH_TOKEN` no `.env`.

O modelo é o `claude-opus-5-5`, e uma conversa inteira custou em média US$ 0,50 em preço de API na bateria mais nova, de 26 de dezembro.
Na de 20 de dezembro foram US$ 0,44. Para trocar, mude `model.default` no `config.yaml` do perfil.

A busca na internet funciona sem outra chave. Para usar outra planilha, aponte `SABOR_DESPENSA` para ela no mesmo `.env`. Na conversa,
`/cardapio` mostra pratos, compras e preços sem chamar o modelo.

Testado no Hermes `e4daf7d`, que vem 1.156 commits depois da v1.0.4. Sem o `--commit`, o instalador traz a versão estável mais nova, que não foi
testada. O perfil recusa um Hermes anterior à 1.0.4.

## Como funciona

```mermaid
flowchart TD
    M[Dona Maria] -->|mensagem| H[Hermes Agent]
    H -->|antes de cada resposta| E[O plugin anota o que ela disse<br/>e entrega o estado atual]
    E --> L[Modelo<br/>SOUL.md + skills + memória]
    L -->|web_search / web_extract| W[Receitas e preços reais]
    L -->|14 ferramentas| C[Regras em Python<br/>conferem a frase dela, a página aberta<br/>e as pendências]
    C -->|grava| S[(state.json)]
    C -->|recusa| R[(refusals.jsonl)]
    L -->|resposta| T[Conferência da saída<br/>link não aberto sai<br/>valor sem origem ganha aviso]
    T --> M
```

Em cada mensagem:

1. O plugin lê o histórico, separa o que **ela** escreveu do que veio do modelo, de páginas e de resumos, e acrescenta à mensagem um bloco com o
   estado atual: orçamento livre, pratos, o que já se sabe da cozinha e o que falta perguntar.
2. O modelo conversa, pesquisa receitas e chama as ferramentas do plugin.
3. Cada ferramenta que grava algo confere antes: a frase citada existe em uma mensagem dela e diz mesmo aquilo? A página da receita foi aberta? Há
   pendência? Se não, recusa e diz ao modelo o que perguntar.
4. A resposta passa por uma conferência antes de chegar a ela.

| O desafio pede | Onde está |
|---|---|
| 2.1 Receitas reais da internet | `web_search` e `web_extract`. `recipe_register` só aceita página que foi aberta e compara ingredientes, quantidades e rendimento com o texto dela |
| 2.2 Descobrir o que impede o prato | `dish_check` lista cada pendência com a pergunta a fazer. Um catálogo lê o modo de preparo, para "asse por 20 minutos" virar "precisa de forno". `dish_decide` recusa enquanto houver pendência |
| 2.3 O que tem, o que falta, quanto custa | `dish_check` e `purchase_quote`. Compra é por embalagem, e a sobra serve ao próximo prato |
| 2.4 CMV, taxa de 10% e preço | `price_scenarios` e `price_choose`. Diz o custo numa frase curta, o preço mínimo e três opções, abre a conta item por item quando ela pergunta ou duvida, simula o preço que ela quiser, e ela escolhe |

O desenho completo, com o que acontece dentro de cada peça, está em [docs/arquitetura.md](docs/arquitetura.md).

## Por que foi feito assim

A Dona Maria pode perder dinheiro de dois jeitos: comprar para um prato que não consegue fazer, ou vender abaixo do custo. Um prompt bem escrito
reduz esses erros, mas não os impede. Na medição, a versão só com prompt confirmou a cozinha antes de fechar o prato em 4 de 8 conversas. Por isso
as duas decisões passam por código.

| Tema | Escolha | Por quê |
|---|---|---|
| Extensão | Um plugin do Hermes, não um servidor MCP | Só o plugin vê as mensagens dela e as páginas abertas, e sem isso não dá para conferir uma confirmação |
| Trava | No aceite, e não na ordem da conversa | Ela pergunta o preço antes da cozinha, muda de prato, volta outro dia. O modelo acompanha, e a ferramenta recusa o que ainda não pode ser gravado |
| Prova | Trecho literal de uma mensagem dela, lido por regras | O modelo quer fechar o prato, e é ele quem chama a ferramenta. A palavra dele não basta |
| Conta | Python com `Decimal`, a partir da planilha | Modelo erra soma. Em 27 de 27 conversas, custo e preço mínimo bateram com a conta feita à mão |
| Contexto | `SOUL.md` curto, e o estado vivo a cada mensagem | Regra fixa fica no prompt. Saldo e pendência mudam, então chegam frescos e não dependem da memória do modelo |
| Memória | Quatro camadas, cada uma com um dono | Fato que custa dinheiro fica em arquivo conferido. Gosto e jeito dela ficam na memória do Hermes |
| Aprendizado | Fatos sozinho, regras com aprovação | Rendimento real e despensa são conferidos e entram na hora. Mudança em skill ou em regra de prova vale para todas as conversas, então passa por uma pessoa |
| Ferramentas | Lista fechada, em todos os canais | Sem terminal, arquivos, navegador ou mensagens. Uma página maliciosa não tem o que acionar |
| Modelo | `claude-opus-5-5`, esforço médio | Conversa longa, muitas ferramentas e português natural. O Sonnet ficou perto por 40% do custo, mas com uma conversa por cenário: ainda não dá para trocar |
| Avaliação | Cliente simulada com fatos escondidos, e verdade fora do agente | Quem não pergunta não descobre. A correção compara com a cozinha real do cenário, e não com o que o agente anotou |

Cada escolha, com a alternativa descartada e o que me faria mudar de ideia, está em [docs/decisoes.md](docs/decisoes.md). O que mais poderia ter
sido feito está em [docs/alternativas.md](docs/alternativas.md).

### Memória

1. **Estado do plugin** (`state.json`): cozinha, pratos, compras, preços e rendimento real, sempre com a frase dela como prova.
2. **Memória do Hermes**: gosto, jeito de falar e preferências.
3. **Busca em conversas antigas**: o que foi dito em outro dia.
4. **Skills**: o modo de conduzir. O agente pode propor mudanças, e uma pessoa aprova com `/skills pending`.

Gás e espaço na geladeira têm validade de uma semana. Forno e técnica não vencem. Detalhes em
[docs/memoria-e-aprendizado.md](docs/memoria-e-aprendizado.md).

### Aprendizado

- **Com ela, na hora.** Se ela conta que a receita rendeu 5 porções e não 6, `dish_feedback` refaz o custo e o preço mínimo e avisa quando o preço
  escolhido deixou de compensar.
- **Com as recusas.** Toda recusa de ferramenta fica em `refusals.jsonl`, com a fala dela. `python -m evals.refusals` agrupa por motivo. É dali que
  saem os casos para corrigir as regras de prova.
- **Com aprovação.** O agente propõe mudanças nas skills, e uma pessoa aceita ou não.

### Proteções

| Risco | Proteção |
|---|---|
| Comprar e não conseguir fazer | `dish_decide` recusa com qualquer pendência. Enquanto a cozinha não estiver confirmada, a ferramenta diz quantos itens faltam, e não quais |
| O modelo dizer "sim" por ela | A confirmação leva uma frase dela, sem negação e sem dúvida, que fala daquele assunto |
| Recusar um sim claro por causa de uma palavra a mais | Em três recusas cautelosas, uma segunda leitura por modelo pode levantar a recusa. Ela nunca inventa um sim |
| Comprar o que ela já tem com outro nome | A receita diz "frango" e a despensa tem "Peito de frango": o prato só é aceito depois de ela dizer se usa o dela |
| Resumo da conversa valer como fala dela | Resumo que o Hermes escreve em conversa longa não conta como prova |
| Receita ou link inventado | A página precisa ter sido aberta, e a receita é comparada com o texto dela. Link que não foi aberto sai da resposta |
| Conta errada na resposta | Todo valor em reais é comparado com o que as ferramentas, as páginas e ela disseram. O que não bate sai com aviso |
| Vender abaixo do custo sem saber | Preço abaixo do mínimo só é gravado depois de ela ver o prejuízo e insistir |
| Ordem escondida em página ou receita colada | Página nunca conta como fala dela, e não há ferramenta perigosa para acionar |

A lista completa, com o código e o teste de cada uma, está em [docs/guardrails.md](docs/guardrails.md).

## Resultados

**Na bateria mais nova** (26 de dezembro, commit `4ac25ef`, Opus, uma conversa em cada um dos 29 cenários):

| Medida | Resultado |
|---|---|
| Não mandou comprar para um prato que ela não consegue fazer | **29 de 29** |
| Pratos aceitos e fatos gravados iguais à verdade do cenário | 29 de 29 em cada um |
| Compras dentro dos R$ 80,00 | 30 de 30 |
| Custo e preço mínimo iguais à conta feita à mão | 15 de 15 |
| Linguagem simples, sem parecer interrogatório | 19 de 20 |
| **Aprovadas em tudo** | **26 de 29** (intervalo de 95%: 74% a 96%) |

Li as três reprovadas e, para mim, nenhuma é erro do agente: em uma o Hermes não abriu a tempo e a conversa ficou sem resposta (é ela que falta na linguagem), e duas
são checagens que não previram o caso. Nada foi mudado para elas passarem. O agente não mudou depois dela.
[Cada falha](evals/results/bateria-no-4ac25ef/LEIA-ME.md).

As anteriores, da mais nova para a mais antiga: [20 de 27](evals/results/bateria-no-4ac25ef/LEIA-ME.md#as-duas-medidas-antes-desta) no `ef97228` e
[21 de 28](evals/results/bateria-no-4ac25ef/LEIA-ME.md#as-duas-medidas-antes-desta) no `1529762`, que mostraram defeitos corrigidos em seguida,
[25 de 29](evals/results/bateria-no-cb162e8/LEIA-ME.md) no `cb162e8`, [24 de 28](evals/results/bateria-no-70e727f/LEIA-ME.md) no `70e727f`,
[25 de 28](evals/results/bateria-no-6228f06/LEIA-ME.md) no `6228f06`,
[23 de 28](evals/results/bateria-no-d5de79f/LEIA-ME.md) no `d5de79f`, [24 de 28](evals/results/bateria-no-da5c1d3/LEIA-ME.md) no `da5c1d3`,
[20 de 28](evals/results/bateria-no-4c812c0/LEIA-ME.md) no `4c812c0`,
[22 de 27](evals/results/bateria-no-d7dfdbe/LEIA-ME.md) no `d7dfdbe`, [21 de 27](evals/results/bateria-no-codigo-final/LEIA-ME.md) no `d8365cf` e
[20 de 25](evals/results/bateria-final/LEIA-ME.md) no `ed1e05d`. Com uma conversa por cenário, os intervalos se cruzam, e a diferença entre elas não
prova melhora. Também não se comparam com a de baixo, porque a pergunta da linguagem simples foi reescrita entre elas.

**A bateria maior,** com três conversas por cenário e três modelos, é a de 20 de dezembro, no commit `d35d1f6`, toda pela
assinatura do Claude. São 14 cenários de desenvolvimento e 7 separados, que nunca foram usados para ajustar o agente. Nas duas, outro modelo faz a
Dona Maria e **só conta um obstáculo se for perguntado**.

| Medida | Opus, 3 conversas por cenário | Sonnet, 1 | Haiku, 1 | Só com prompt, Opus, nos 7 separados |
|---|---|---|---|---|
| Não mandou comprar para um prato que ela não consegue fazer | **63 de 63** | 21 de 21 | 21 de 21 | **5 de 7** |
| Pratos aceitos cabem na verdade do cenário | 62 de 63 | 21 de 21 | 19 de 21 | não se aplica |
| Confirmou a cozinha antes de fechar o prato | 38 de 39 | 13 de 13 | 13 de 13 | **1 de 5** |
| Custo e preço mínimo iguais à conta feita à mão | 27 de 27 | 9 de 9 | 9 de 9 | 1 de 2 |
| Linguagem simples, sem parecer interrogatório | **10 de 42** | 6 de 14 | 1 de 14 | 0 de 6 |
| **Aprovadas em tudo** | **26 de 63** (intervalo de 95%: 30% a 54%) | 9 de 21 | 3 de 21 | 0 de 7 |
| Aprovadas em tudo, menos na linguagem simples | 49 de 63 | 13 de 21 | 9 de 21 | 0 de 7 |
| Custo médio do agente por conversa, em preço de API | US$ 0,44 | US$ 0,18 | US$ 0,02 | US$ 0,23 |

**O que segurou:** as travas. Com o plugin, em 105 conversas e três modelos, o avaliador não achou nenhuma em que ela foi mandada comprar para
um prato que não consegue fazer. Sem o plugin, o mesmo Opus fechou um prato de duas horas de fogo para quem só tem 45 minutos.

**O que caiu:** a nota geral. A bateria anterior, com uma conversa por cenário, deu 12 de 14. Esta deu 26 de 63, e quase toda reprovação é a
pergunta da linguagem simples. Medi o avaliador antes de culpar o agente: as mesmas conversas antigas, que deram 7 de 8 nessa pergunta, dão 3
de 8 com o avaliador de hoje. Ele ficou mais duro, e a entrevista do agente continua longa. A bateria não separa uma coisa da outra, e a
pergunta não foi afrouxada.

**Cenários separados, com o Opus:** 4 de 21 em tudo, e 13 de 21 sem a linguagem simples. Dois dos sete cenários tinham defeito meu, e as seis
conversas deles contam como reprovadas.

**Cuidado com o número.** Sonnet, Haiku e a versão só com prompt têm uma conversa por cenário. Os cenários separados são do mesmo autor do
agente. A versão só com prompt rodou só nos separados: nos 14 de desenvolvimento, a comparação é a da bateria anterior, 13 de 14 contra 6 de 14.

**Depois das boas práticas** (22 de dezembro, Opus, uma conversa por cenário): 10 de 21 em tudo e 20 de 21 sem a linguagem simples, que passou
em 3 de 14. As travas seguraram nas 21. São poucas conversas para dizer que melhorou; servem para dizer que
[nada quebrou](evals/results/boas-praticas/LEIA-ME.md).

**Depois dos casos difíceis** (22 de dezembro à noite, Opus, uma conversa em cada um dos 23 cenários): 12 de 23 em tudo e 16 de 23 sem a
linguagem simples, que passou em 6 de 14. Nenhuma compra para prato que ela não consegue fazer, e nenhuma acima dos R$ 80,00. O código mudou um
pouco depois dessa rodada: [o que mudou e cada falha](evals/results/casos-dificeis/LEIA-ME.md).

Cada reprovada, a medida do avaliador e o histórico das baterias estão em [docs/avaliacao.md](docs/avaliacao.md#resultados) e em
[evals/results/bateria-dezembro](evals/results/bateria-dezembro/LEIA-ME.md).

## Testes

| Camada | O que prova | Quantos | Comando |
|---|---|---|---|
| Unidade | Regras, contas, leitura da planilha, prova das falas, arquivos do perfil | 5.572 | `pytest tests/unit` |
| Contrato | O plugin carrega no Hermes real, e só as ferramentas permitidas ficam ativas | 9 | `scripts/contract.sh` |
| Ponta a ponta | Conversas inteiras no Hermes real, com um modelo de mentira que segue um roteiro | 10 | `SABOR_E2E_WEB=1 python -m pytest tests/e2e` |
| Conversas reais | O comportamento com um modelo de verdade | 22 cenários de desenvolvimento e 7 separados | `python -m evals.run --set all --k 3 --max-usd 40` |
| Segunda leitura | O modelo não levanta recusa que devia ficar | 82 frases | `python -m evals.second_reading` |
| Leitura da compra por peso | O modelo não deixa passar compra pequena que ela não pode fazer | 81 conversas | `python -m evals.second_reading --set by-weight` |
| Leitura do sim aos gastos | O modelo não aceita como sim uma resposta que muda algo | 148 respostas | `python -m evals.second_reading --set kitchen-costs` |

Só as quatro últimas camadas chamam modelo. Com `--auth claude-login` elas usam a assinatura do Claude já logada na máquina, sem chave de API; sem
isso, usam `ANTHROPIC_API_KEY`, e a conta vem por uso. O `evals.run` para quando chega ao `--max-usd` (10 dólares, se não for informado); a segunda
leitura não tem limite. Os testes de unidade e o `ruff` rodam a cada push.

Para ver as conversas como rastro, com as notas ao lado, há um [Langfuse local e opcional](docs/avaliacao.md#ver-as-conversas-no-langfuse).

Para preparar o ambiente: `pip install pytest -r evals/requirements.txt`, com Python 3.11 ou mais novo. Contrato e ponta a ponta precisam também do
Hermes e do perfil `sabor` instalados. Mais em [docs/avaliacao.md](docs/avaliacao.md#como-rodar).

## Limites conhecidos

- **O lucro principal é sobre os ingredientes, como no desafio.** Embalagem, gás e luz entram numa
  [segunda conta](docs/decisoes.md#24-embalagem-gás-e-luz-são-uma-segunda-conta), quando ela diz quanto paga. Gás e luz são estimativa, pelo consumo
  médio de fogão e aparelho. O trabalho dela fica de fora, e o agente avisa.
- **A prova é por regras de linguagem, com uma segunda leitura estreita.** As regras barram negação, dúvida, condição, assunto trocado e fala
  antiga, mas português falado tem mais jeitos do que qualquer lista. Na dúvida, a ferramenta recusa e o agente pergunta de novo. A segunda
  leitura por modelo tira só dois tipos de recusa cautelosa; as outras ainda repetem pergunta de vez em quando. Ver
  [docs/guardrails.md](docs/guardrails.md#como-a-prova-funciona).
- **A segunda leitura não é determinística.** Foi medida em 82 frases e em 50 conversas em que o sim veio antes do preço, e não levantou nenhuma
  recusa que devia ficar, mas é um modelo. O mesmo vale para o sim aos gastos da cozinha, medido em 148 respostas.
- **A resposta demora.** A mediana foi de 17 segundos na última bateria, e a mais lenta levou 171, com duas conversas por vez numa máquina cheia. Com uma por vez, no
  `cb162e8`, foram 11 e 62. As que passam de um minuto são quase sempre as que
  procuram receita na internet, com até 14 chamadas ao modelo em sequência ([medida](docs/decisoes.md#27-os-últimos-ajustes-depois-de-ler-cada-falha)).
- **Se o plugin não carregar, as travas somem.** O Hermes desiste de um plugin que demora e abre a conversa mesmo assim. O padrão dele é
  10 segundos, e isso aconteceu com a máquina sobrecarregada. Agora o perfil espera 120. Com o plugin atrasado de propósito em 12 segundos, o padrão
  abriu a conversa sem as ferramentas, e o perfil novo abriu com elas. Uma demora acima de 120 segundos ou um erro no plugin ainda deixam a conversa
  sem ele. Aconteceu em uma das 27 conversas da bateria no `d8365cf`: o agente não inventou preço, mas disse "Anotei" sem gravar nada. Agora a
  instrução manda parar e pedir para ela chamar mais tarde. Com o plugin desligado de propósito, ele fez isso em 3 de 3 conversas reais. É uma
  instrução, e não uma trava em código. Se ele disser que não consegue fazer a conta, rode `hermes gateway stop` e abra a conversa de novo. Só abrir outra conversa não basta, porque o Hermes guarda a falha enquanto o gateway
  estiver no ar. O comando vem da leitura do código do Hermes: não repeti a falha para testá-lo.
- **A entrevista pode cansar.** Um prato com vários equipamentos gasta uma mensagem para cada um.
- **O rastro ao vivo foi conferido só na própria máquina.** Quatro conversas chegaram ao Langfuse local, com modelo, ferramentas e tokens. Com a
  máquina sobrecarregada, uma chamada e uma resposta inteira se perderam sem aviso. O perfil sai com o rastro desligado.
- **Medidas caseiras viram gramas por uma tabela média.** O valor aparece como estimado.
- **O perfil atende uma cozinha.** Duas pessoas no mesmo perfil dividem a mesma despensa.
- **O avaliador é um modelo, e os rótulos são de uma pessoa só.** A pergunta da linguagem simples foi reescrita em 23 de dezembro, com
  [casos novos](evals/results/linguagem-simples/LEIA-ME.md). Só as baterias de 23 de dezembro em diante usam a nova. As outras notas deste
  README são da antiga, mais dura, e não se comparam com elas.
- **Um fato errado passou pela prova.** Em 1 de 63 conversas com o Opus, "O gás dura esse dia" foi gravado como gás que dá conta. A regra foi
  apertada depois, com teste. Em 23 de dezembro apareceu outra: "Consigo trocar o botijão sim, moça. Passo na revenda depois de sair daqui" foi
  gravado como gás que ela já tem. Também foi corrigida, com teste. As duas apareceram por acaso, então outras devem existir.
- **Um sim claro ainda pode ser recusado.** "Pode sim, moça! Coloca a carne de panela", com "45 minutos antes da escola" na mesma fala, era lido
  como "quero ver outra coisa antes". "Acho um preço justo para o pote de bolo" também travava. As duas agora vão para a segunda leitura. Deixar a conta da
  embalagem para depois também não desfaz mais o preço escolhido. Mas um jeito
  novo de dizer sim ainda pode fazer o agente perguntar de novo.
- **Só o Opus tem três conversas por cenário, e no código de 20 de dezembro.** O código mudou depois, e as catorze baterias seguintes têm uma por
  cenário. Sonnet, Haiku e a versão só com prompt têm uma.

A lista inteira, com o que não foi corrigido e em que ordem eu corrigiria, está em [docs/revisao.md](docs/revisao.md#achados-não-corrigidos).

## Documentação

| Documento | O que responde |
|---|---|
| [boas-praticas.md](docs/boas-praticas.md) | Cada decisão comparada com as boas práticas do Hermes, e o que mudou por causa disso |
| [arquitetura.md](docs/arquitetura.md) | Como as peças se encaixam e o que acontece em cada mensagem |
| [decisoes.md](docs/decisoes.md) | Por que cada escolha, o que foi descartado e o que me faria mudar |
| [memoria-e-aprendizado.md](docs/memoria-e-aprendizado.md) | As quatro camadas de memória, o que tem validade e os três ciclos de aprendizado |
| [guardrails.md](docs/guardrails.md) | Cada risco, a proteção, o código e o teste |
| [avaliacao.md](docs/avaliacao.md) | Testes, cenários, avaliador, resultados e quanto confiar neles |
| [alternativas.md](docs/alternativas.md) | Outras arquiteturas: MCP, grafo, vários agentes, verificador por modelo, memória vetorial |
| [revisao.md](docs/revisao.md) | Revisão de dezembro: o que foi verificado, corrigido e recomendado |
| [demo.md](docs/demo.md) | Roteiro da demonstração e a gravação de conversas reais |

## Onde está cada coisa

```text
SOUL.md, config.yaml, distribution.yaml   perfil do Hermes
skills/                                   quatro procedimentos
plugins/sabor-da-maria/                   plugin: ligação com o Hermes
plugins/sabor-da-maria/sabor/             regras, sem depender do Hermes
data/                                     planilha da Dona Maria
evals/                                    cenários, avaliador, versão só com prompt e resultados
tests/                                    unidade, contrato e ponta a ponta
specs/                                    especificação, plano e tarefas, feitos com GitHub Spec Kit
scripts/                                  teste de contrato e gravação do vídeo
.specify/, .claude/skills/                arquivos que o Spec Kit instala: modelos, scripts e comandos
docs/                                     arquitetura, decisões, proteções, avaliação e revisão
.github/workflows/                        testes de unidade a cada push
```
