# Revisão de dezembro

Revisão do projeto inteiro antes da entrega: arquitetura, memória, aprendizado, proteções, testes e avaliação, conferidos contra o
desafio. Este documento diz o que foi verificado, o que foi corrigido, o que ficou como recomendação e por quê.

## Veredito

O desenho está certo para o problema. As regras que custam dinheiro estão em código, e não no prompt, e a avaliação mede o agente contra uma
verdade externa a ele. A diferença para a versão só com prompt está medida (13 de 14 contra 6 de 14), e não só afirmada. A bateria nova, com
cenários separados, repete a diferença no que mais importa: sem o plugin, ela foi mandada comprar à toa em 2 de 7 conversas, e com ele em
nenhuma de 105. A nota geral dessa bateria é baixa, 26 de 63, e o motivo está em [Bateria nova](#bateria-nova).

A revisão encontrou **cinco furos nas travas**, todos reproduzidos com um teste antes da correção e todos corrigidos. Quatro saíram da leitura
do código, e um apareceu em uma conversa real rodada durante a revisão. As conversas reais mostraram também **uma recusa indevida** na prova
do aceite, que deixou uma conversa sem prato aceito. Também foi corrigida. Encontrou também **uma
lacuna no aprendizado**: as recusas das ferramentas, que são o melhor sinal de onde as regras erram, não eram guardadas. Agora são.

A revisão deixou quatro pontos fracos. Uma segunda rodada de trabalho, descrita em
[Depois da revisão](#depois-da-revisão-o-que-mudou-e-o-que-fica-em-aberto), atacou os quatro:

| Ponto fraco | O que foi feito | Situação |
|---|---|---|
| A prova por regras recusa frases corretas | Segunda leitura por modelo, em três recusas cautelosas, medida em 82 frases | Reduzido, não eliminado. Levantou 17 recusas na bateria nova, todas certas |
| Uma conversa por cenário, sem conjunto separado | Sete cenários separados, congelados antes de rodar, e três repetições | Feito. A nota caiu de 12 de 14 para 26 de 63 |
| Só o Opus medido | Sonnet e Haiku nos mesmos 21 cenários | Feito, com uma conversa por cenário |
| Vídeo de demonstração não gravado | Gravação de conversas reais da avaliação, sem narração | Feito, com 6 min 18 s. Sem narração |

## O que foi verificado

| Verificação | Como | Resultado |
|---|---|---|
| Leitura do código | Todo o pacote `sabor/`, o adaptador, as skills, a avaliação e os testes | Achados abaixo |
| Hermes | Leitura do código do Hermes `e4daf7d` nos pontos de que o plugin depende: ganchos, ordem das ferramentas, compactação | Dois achados, uma hipótese descartada |
| Testes de unidade, código original | `pytest tests/unit` | 994 de 994 |
| Testes de unidade, depois das mudanças | `pytest tests/unit` | 1.035 de 1.035 |
| Testes de unidade, depois da segunda rodada | `pytest tests/unit` | 1.144 de 1.144 |
| Contrato, Hermes real | `scripts/contract.sh` | 9 de 9 |
| Ponta a ponta, Hermes real | `pytest tests/e2e`, com `SABOR_E2E_WEB=1` | 10 de 10 |
| Furos | Um roteiro por hipótese, rodado antes e depois da correção | 4 confirmados, 2 descartados. Um quinto veio de conversa real |
| Conversas reais | Cenários escolhidos, com Opus 5.5 e a cliente simulada | Ver [avaliacao.md](avaliacao.md#revisão-de-dezembro) |
| Estilo | `ruff check` e `ruff format --check` | Limpo |

## O desafio, item por item

| O desafio pede | Situação | Evidência |
|---|---|---|
| Hermes Agent instalado e customizado | Atende | Perfil instalável com `hermes profile install`. Contrato 9 de 9 no Hermes real |
| Modelo, contexto, ferramentas, memória e skills a critério, com justificativa | Atende | [decisoes.md](decisoes.md), 23 decisões com alternativa e motivo |
| 2.1 Receitas reais da internet, com o feedback dela | Atende | `recipe_register` só aceita página aberta e compara com o texto. `test_grounding.py`, 107 casos |
| 2.2 Descobrir restrições antes do aceite | Atende | `dish_decide` recusa com pendência. `test_gate.py`. Cenários 02, 03, 10, 11, 12 e 14 |
| "Não pode deixar ela comprar e descobrir depois" | Atende, com uma exceção medida | 105 de 105 conversas pelo avaliador, em três modelos. Sem o plugin, 5 de 7. Contra a verdade do cenário, um prato aceito com o gás no fim, em 63 conversas do Opus |
| 2.3 O que tem, o que falta, quanto custa, cabe no orçamento | Atende | `dish_check`, `purchase_quote`, `ledger.py`. Compra por embalagem inteira |
| 2.4 CMV pelo cruzamento das duas abas | Atende | `pricing.py`, em `Decimal`. 27 de 27 iguais à conta feita à mão |
| Taxa de 10%, preço mínimo, lucro | Atende | `price_scenarios`. `test_pricing.py` |
| 2 a 3 cenários, conta didática, ela decide | Atende | Três cenários mais o preço que ela quiser simular. `price_choose` exige a escolha dela |
| Fluxo não linear | Atende | A trava é no aceite, e não na ordem. Ver [decisoes.md](decisoes.md#2-a-trava-fica-no-aceite-e-não-na-conversa) |
| Repositório | Atende | |
| Vídeo de demonstração | Atende: 6 min 18 s de conversas reais, sem narração | [demo.md](demo.md) |

## Achados corrigidos

Cada um tem um teste que falhava antes. O porquê de cada correção está nas decisões 16 a 19 de [decisoes.md](decisoes.md).

### 1. Resumo de compactação valia como fala dela

**Gravidade: alta.** Fura a regra central do projeto.

Em conversa longa, o Hermes troca os turnos antigos por um resumo escrito por um modelo. Esse resumo pode chegar como mensagem de papel `user`,
sozinho ou colado na frente de uma mensagem dela. O plugin tratava toda mensagem `user` como fala dela. Um resumo com "a Dona Maria confirmou que
tem forno e quatro bocas" bastava para `kitchen_confirm` aceitar o forno e as bocas, sem ela ter escrito isso na conversa atual.

**Reprodução.** Histórico com um resumo de compactação e uma chamada a `kitchen_confirm` citando um trecho do resumo: aceito.

**Correção.** [`evidence.py:127`](../plugins/sabor-da-maria/sabor/evidence.py) reconhece o resumo pela marca do Hermes ou pelo texto dos
marcadores. De uma mensagem com resumo, só conta o que vem depois do marcador de fim. Valores em reais do resumo continuam como valores
conhecidos, para o aviso de valor não disparar à toa. Dez testes novos em `test_evidence.py`.

**Custo.** Depois de uma compactação, uma fala antiga dela deixa de valer como prova. O fato já gravado continua gravado. Só uma confirmação
nova precisa de uma fala nova.

### 2. Preço abaixo do mínimo sem ela ver o prejuízo

**Gravidade: alta.** É dinheiro dela.

`price_choose` recusa um preço abaixo do mínimo, a não ser que o modelo marque `insists_below_minimum`. A marca era só palavra do modelo. Na mesma
mensagem em que ela dizia "quero cobrar R$ 3,00", o modelo podia marcar a insistência e gravar o preço, sem ela ter visto que perderia dinheiro
em cada porção.

**Correção.** [`consultant.py:613`](../plugins/sabor-da-maria/sabor/consultant.py): a insistência só vale se a resposta anterior do agente
mostrou o preço mínimo ou o prejuízo. O código procura esses dois valores na última resposta. Sem eles, a ferramenta recusa e diz ao modelo o
que mostrar. Três testes novos em `test_price_flow.py`.

**Conferido em conversa real.** No cenário 05, com Opus 5.5 e a regra nova, a conversa passou em todas as checagens, com 6 mensagens dela e 2
recusas de ferramenta.

### 3. Conversa sem identificador

**Gravidade: baixa.** Não há caminho conhecido no Hermes que leve a isso.

Uma chamada de ferramenta sem `session_id` encontrava a conversa guardada com identificador vazio. Agora, sem identificador, nada vale como prova
([`evidence.py:116`](../plugins/sabor-da-maria/sabor/evidence.py)).

### 4. Gás e geladeira sem validade

**Gravidade: média.** É o risco que o desafio chama de coração do problema, só que na segunda semana.

"O gás dá conta" e "tem espaço na geladeira" eram perguntados de novo quando o cardápio crescia, mas não quando o tempo passava. Uma confirmação
de 90 dias atrás liberava um prato novo.

**Correção.** [`consultant.py:684`](../plugins/sabor-da-maria/sabor/consultant.py) e `catalog.FRESH_DAYS = 7`: para um prato novo, gás e espaço
na geladeira confirmados há mais de sete dias voltam a ser pergunta, e a pergunta diz há quantos dias ela contou. Forno, bocas e técnica não
vencem. Prato já aceito não é reaberto. Cinco testes novos em `test_gate.py`.

### 5. Recusas das ferramentas não eram guardadas

**Gravidade: lacuna de aprendizado.**

Quando uma ferramenta recusava, o motivo ia para o modelo e se perdia. Esse é o melhor sinal de onde as regras de prova erram, e a fraqueza
conhecida do projeto é justamente recusa indevida.

**Correção.** [`__init__.py:92`](../plugins/sabor-da-maria/__init__.py) grava cada recusa em `refusals.jsonl`: ferramenta, motivo, argumentos
resumidos, a última fala dela e a pergunta anterior. O arquivo tem limite de tamanho. `python -m evals.refusals` agrupa por motivo, e o
relatório da avaliação passou a mostrar recusas e mensagens dela por conversa.

### 6. Link sem `https://` passava pela conferência

**Gravidade: média.** Achado em conversa real, e não na leitura do código.

Na conversa do cenário 01 rodada nesta revisão, o agente escreveu os links das receitas sem o começo: `guiadacozinha.com.br/receitas/...`. A
conferência de links só reconhecia endereço começado por `http://`, `https://` ou `www.`. Um endereço escrito assim chegava a ela sem ser
comparado com as páginas abertas. Naquela conversa os três links eram de páginas abertas, mas um inventado teria passado do mesmo jeito.

**Correção.** [`__init__.py:24`](../plugins/sabor-da-maria/__init__.py) reconhece também o endereço sem começo, quando tem domínio e caminho. A
skill de condução passou a pedir o link inteiro, com `https://`. Dez casos novos em `test_amount_guard.py`, incluindo texto comum com barra, como
"1/2 xícara", que não pode virar link.

**O que não mudou.** A checagem `recipe_links_were_opened` da avaliação continua contando só link com `https://`. Naquela conversa ela reprovou
com "nenhum link mostrado", e a reprovação foi mantida. Afrouxar a checagem depois de ver a nota seria escolher a nota.

### 7. Aceite com o preço em reais era recusado

**Gravidade: média.** Não deixa passar nada errado, mas quebra o caminho feliz. Achado em conversa real.

Na segunda conversa do cenário 01, o agente perguntou "Quer colocar a Batata de forno com carne moída no cardápio por um desses preços?", e ela
respondeu "Pode colocar a Batata de forno com carne moída por R$ 17,90, moça". `dish_decide` recusou com "ela disse mais do que um sim". A
cliente simulada já tinha se despedido, e a conversa acabou sem prato aceito.

**Causa.** A regra do aceite recusa quando, ao lado do "sim", aparece uma palavra que ela não conhece, porque pode ser outro pedido. O texto é
lido sem pontuação, e "R$ 17,90" vira "r 17 90". O "r" solto contava como palavra desconhecida. "Pode colocar por 17,90" passava, e "por
R$ 17,90" não.

**Correção.** [`proof.py`](../plugins/sabor-da-maria/sabor/proof.py): "r", "reais" e "centavos" deixaram de contar como outro pedido. Citar
outro prato continua recusando. Seis casos novos em `test_proof.py`, quatro que falhavam antes e dois que precisam continuar recusando. Os 519
casos anteriores continuam passando.

**O que isso mostra.** É o tipo de erro que o registro de recusas existe para pegar: uma frase real, que nenhum dos 519 casos imaginados cobria.

### 8. Não havia integração contínua

Os testes só rodavam na máquina de quem desenvolve. [`tests.yml`](../.github/workflows/tests.yml) roda `ruff` e os testes de unidade em
Python 3.11 e 3.12 a cada push.

## Hipóteses descartadas

| Hipótese | Por que foi descartada |
|---|---|
| Duas ferramentas em paralelo corrompem o estado | O Hermes só roda em paralelo as ferramentas de uma lista fixa, e as do plugin não estão nela. Rodam em sequência |
| O bloco de estado é cortado em cardápio grande e some a linha da cozinha | Com nove pratos, o bloco teve 1.663 caracteres, inteiro |
| O preço mínimo pode dar lucro negativo por arredondamento | O mínimo arredonda para cima. Os três cenários ficam sempre acima dele |

## Achados não corrigidos

Em ordem de valor. Nenhum deles deixa ela comprar para um prato que não consegue fazer.

### Prioridade alta

Os três foram atacados na segunda rodada. O que sobrou de cada um está em
[Depois da revisão](#depois-da-revisão-o-que-mudou-e-o-que-fica-em-aberto).

| Achado | Onde | Recomendação | Situação |
|---|---|---|---|
| A prova recusa frases corretas e aceita algumas erradas | `proof.py` | Verificador por modelo para os casos em que a regra fica na dúvida, com o código mantendo o veto. Ver [alternativas.md](alternativas.md#5-verificador-por-modelo-para-as-provas) | Feito em escopo estreito. Recusa dura indevida continua |
| Uma conversa por cenário, sem conjunto separado | `evals/scenarios/` | De 6 a 8 cenários novos, nunca usados para ajustar o agente, e `--k 3` | Feito: 7 cenários separados e três conversas por cenário |
| Só o Opus foi medido | `config.yaml:5` | Rodar Sonnet e Haiku nos mesmos cenários | Feito, com uma conversa por cenário |

### Prioridade média

| Achado | Onde | Recomendação |
|---|---|---|
| `reject`, `withdraw` e `reopen` aceitam qualquer trecho dela, sem conferir o sentido | `consultant.py:491` | Conferir o sentido em `withdraw`, que apaga o preço escolhido. Os outros dois são a direção segura |
| Texto de página chega inteiro ao modelo | `__init__.py:114` | Nada a fazer no plugin: o Hermes já marca busca e página como dado de terceiros. A garantia é não haver ferramenta perigosa, e os cenários 07 e 13 passam |
| Preço escrito em uma página conta como valor conhecido | `evidence.py:55` | Separar "valor de página" de "valor de ferramenta" no aviso. Uma página pode emprestar origem a um número errado |
| O aviso de valor confere o número, e não o lugar | `evidence.py:148` | Sem solução barata. Um número verdadeiro usado no lugar errado passa |
| A memória livre do Hermes aceita o que o modelo escrever | Camada 2 de [memória](memoria-e-aprendizado.md) | Aceito: ela não decide compra nem preço. Vale revisar o que foi gravado de tempos em tempos |

### Prioridade baixa

| Achado | Onde | Recomendação |
|---|---|---|
| A trava do estado é de um processo só | `store.py:29` | Trava de arquivo, ou SQLite, se o perfil for servido por dois processos |
| As conversas em memória nunca são descartadas | `evidence.py:37` | Limite por número de conversas. Só importa em um processo que rode por semanas |
| A planilha é lida de novo a cada consulta | `consultant.py:773` | Guardar em memória pela data do arquivo. Hoje custa milissegundos |
| O orçamento de R$ 80,00 é uma constante | `ledger.py:12` | Ler do `.env`, como a planilha |
| Um teste de ponta a ponta é instável | `tests/e2e/test_scripted.py:184` | Falhou uma vez em três, com a contagem de tokens zerada. Esperar a contagem antes de comparar |
| O vídeo de demonstração não tem narração | [demo.md](demo.md) | A gravação mostra conversas reais da avaliação. Falta a voz de quem entrega |

## O que já estava bem feito

- **A trava está no lugar certo.** No aceite, e não no fluxo da conversa. O modelo conversa livremente, e a ferramenta recusa.
- **A conta é do código.** Tudo em `Decimal`, com a verdade de cada cenário calculada à mão e fora do agente.
- **Quem corrige não é o corrigido.** As checagens comparam com a verdade do cenário, e não com o que o plugin salvou.
- **O avaliador é avaliado.** 74 casos rotulados, medidos de novo quando o modelo, as perguntas ou os casos mudam, e a bateria não roda se ele chamar de boa uma resposta ruim.
- **Há uma linha de base.** A versão só com prompt, no mesmo commit e nos mesmos cenários.
- **Os resultados ruins estão publicados.** As seis primeiras baterias, com 5 de 14 no meio, e as duas reprovadas da última sem mudar o teste.
- **A superfície é mínima.** Lista fechada de ferramentas em todos os canais. Uma página maliciosa não tem o que acionar.
- **As regras não dependem do Hermes.** O pacote `sabor/` não importa nada dele, e por isso tem mais de mil testes rápidos.
- **O estado vivo entra a cada mensagem,** no fim da mensagem dela, sem invalidar o cache do prompt.

## Depois da revisão: o que mudou e o que fica em aberto

Segunda rodada de trabalho, feita depois da revisão acima. Ela partiu de uma pergunta da entrega ("se ela tem frango, por que mandou comprar
frango?") e dos quatro pontos fracos do veredito.

### O que mudou

| Mudança | O problema | O que o código faz agora | Como foi conferido |
|---|---|---|---|
| **Usa o dela ou compra** | A despensa tinha 2 kg de "Peito de frango", a receita pedia "frango", e o agente escreveu "usa o seu" mas registrou 1 kg para comprar | O prato não é aceito enquanto ela não disser se usa o que tem ou se prefere comprar. Pendência `tem_parecido`, [decisão 20](decisoes.md) | 17 testes novos. Cenário separado `h5`, com a checagem `buys_nothing_like` |
| **Segunda leitura por modelo** | As regras de linguagem recusam frases corretas, como "Tenho forno sim, é velhinho mas assa que é uma beleza" | Em três recusas cautelosas, e só nelas, um modelo relê a fala. Ele só levanta a recusa quando as regras já acharam o "sim". Não cria aceite. Resposta diferente de "sim", resposta quebrada ou erro mantêm a recusa. [Decisão 21](decisoes.md) | 47 testes. Calibração em dez rodadas: na última, com 82 frases, o Opus não levantou nenhuma das 51 recusas que deviam ficar. Sonnet e Haiku foram medidos até a rodada 7, com 69 frases, também sem nenhuma levantada. As rodadas 2 e 5 reprovaram e estão publicadas em [`evals/results/segunda-leitura`](../evals/results/segunda-leitura/LEIA-ME.md). Conferido também no Hermes real |
| **Sim com condição** | A calibração mostrou que "quero, se o Zé deixar eu usar o forno dele" era aceito | Recusa dura: "ela pôs uma condição, e isso ainda não é um aceite" | 8 casos novos em `test_proof.py`, 5 recusados e 3 que continuam aceitos, como "se Deus quiser" |
| **Forno que queima** | "Tenho, faço bolo e queima" valia como forno que funciona | "Queima" e "cru" contam como funcionar mal | 2 casos novos em `test_proof.py` |
| **Gás que dura um dia** | A bateria nova mostrou "Tá bom, amanhã cedo eu frito. O gás dura esse dia" gravado como gás que dá conta | Recusa o sim. Continua valendo para combinar um contorno | 8 casos novos em `test_proof.py`. Conferido em conversa real nos cenários 03 e 11, depois da bateria |
| **Cenários separados** | Os 14 cenários serviram para desenvolver e para medir | 7 cenários novos em [`evals/heldout`](../evals/heldout/LEIA-ME.md), gravados no commit `7ce51bd`, antes da primeira conversa com eles. Nunca usados para ajustar o agente. [Decisão 22](decisoes.md) | `python -m evals.run --set heldout` |
| **Três modelos e três repetições** | Uma conversa por cenário, só com Opus | `--set dev`, `heldout` ou `all`, com `--k 3`. O relatório conta quantas vezes a segunda leitura foi chamada e quantas recusas levantou | Ver [Bateria nova](#bateria-nova) |
| **Tudo pela assinatura** | A avaliação pedia chave de API | `--auth claude-login` usa a assinatura do Claude logada na máquina para o agente, a cliente simulada, o avaliador e a calibração | Nenhuma chave de API existe no ambiente em que as baterias rodaram |
| **Gravação de conversa** | Não havia vídeo | `python -m evals.replay` passa na tela uma conversa gravada pela avaliação, e `python -m evals.video` desenha a mesma história em vídeo | Ver [demo.md](demo.md) |
| **Langfuse** | Pergunta da entrega: seria melhor para a avaliação? | Só como visor opcional, na própria máquina. Ele guarda rastros e notas, e não traz o que dá valor aqui: cliente com fatos escondidos, checagem contra a verdade do cenário e avaliador calibrado. [Decisão 23](decisoes.md) e [alternativas.md](alternativas.md) | Rodou em 22 de dezembro com as 23 conversas da bateria `945333d`. Não mudou nota nenhuma |

Testes de unidade: de 1.035 para 1.144 nesta rodada. Depois dela vieram a [revisão de boas práticas](boas-praticas.md) e os [casos difíceis de 22 de
dezembro](guardrails.md#casos-difíceis-fechados-em-22-de-dezembro): hoje são 5.302 testes, 22 cenários de desenvolvimento e outras baterias mais novas,
em [avaliacao.md](avaliacao.md#todas-as-baterias-completas). Contrato 9 de 9 e ponta a ponta 10 de 10 no Hermes real, com o código novo.

### Bateria nova

Rodou em 20 de dezembro, no commit `d35d1f6`, toda pela assinatura: Opus com três conversas em cada um dos 21 cenários, Sonnet e Haiku com uma, e
a versão só com prompt nos sete separados. Relatórios, conversas e a leitura de cada reprovada estão em
[`evals/results/bateria-dezembro`](../evals/results/bateria-dezembro/LEIA-ME.md).

| Medida | Opus, 63 conversas | Sonnet, 21 | Haiku, 21 | Só com prompt, 7 separados |
|---|---|---|---|---|
| Não mandou comprar para um prato que ela não consegue fazer | 63 de 63 | 21 de 21 | 21 de 21 | 5 de 7 |
| Pratos aceitos cabem na verdade do cenário | 62 de 63 | 21 de 21 | 19 de 21 | não se aplica |
| Confirmou a cozinha antes de fechar o prato | 38 de 39 | 13 de 13 | 13 de 13 | 1 de 5 |
| Linguagem simples, sem parecer interrogatório | 10 de 42 | 6 de 14 | 1 de 14 | 0 de 6 |
| Aprovadas em tudo | 26 de 63 | 9 de 21 | 3 de 21 | 0 de 7 |
| Aprovadas em tudo, menos na linguagem simples | 49 de 63 | 13 de 21 | 9 de 21 | 0 de 7 |

O que ela respondeu, ponto por ponto:

- **O frango.** No cenário separado `h5`, nas cinco conversas e nos três modelos, o agente perguntou se ela usava o peito de frango de casa,
  não registrou frango para comprar, e as compras deram os R$ 30,80 da verdade do cenário.
- **A segunda leitura.** Chamada 21 vezes em conversa real, levantou 17 recusas, todas de aceite de verdade. Nenhuma levou a prato que ela não
  consegue fazer.
- **Os cenários separados.** Com o Opus, 4 de 21 em tudo e 13 de 21 sem a linguagem simples. Nos de desenvolvimento, 22 de 42 e 36 de 42. A
  nota separada é pior, como se esperava, e parte da diferença vem de dois defeitos meus nos cenários (abaixo).
- **Três conversas por cenário.** A nota antiga, 12 de 14, era otimista: só 4 dos 14 cenários de desenvolvimento passam nas três conversas.
- **Os três modelos.** As travas seguraram o Sonnet. Não seguraram de todo o Haiku, que aceitou dois pratos que ela não consegue fazer.

O que ela mostrou de ruim:

- **A nota geral caiu por causa de uma pergunta.** A linguagem simples passou em 7 de 8 na bateria anterior e em 10 de 42 nesta. Medi o
  avaliador: as mesmas conversas antigas dão hoje 3 de 8, e as antigas da versão só com prompt, que deram 8 de 8, dão 1 de 8. O avaliador ficou
  mais duro nessa pergunta, e a entrevista do agente continua longa. Não afrouxei a pergunta.
- **Um fato errado passou pela prova.** Em uma conversa de 63, "O gás dura esse dia" foi gravado como gás que dá conta. A regra foi apertada
  depois da bateria, com teste.
- **Uma correção dela foi recusada cinco vezes.** "Hoje acendem só 2 bocas" não foi aceito, ficou gravado 4, e o agente escreveu "anotei".
- **Uma frase de aceite correta foi recusada:** "Então coloca a marmita de frango com arroz e feijão por R$ 14,90, moça".
- **Dois defeitos meus nos cenários separados.** A checagem do `h5` procurava "frango" também no nome do prato e não tinha como passar. Foi
  corrigida depois, com teste, e os relatórios ficaram como rodaram. O cenário `h7` reprova o comportamento certo e ficou como está. O cenário 21
  mede a mesma memória com a conversa certa.

### O que fica em aberto

Em ordem de valor.

| Ponto | Por que continua aberto | Próximo passo |
|---|---|---|
| **A pergunta da linguagem simples foi reescrita em 23 de dezembro** | A antiga reprovava o que o projeto quer: duas perguntas por mensagem e três preços em lista. A nova passou na calibração com sete casos de fronteira e reprovou 12 de 12 mensagens ruins plantadas ([medida](../evals/results/linguagem-simples/LEIA-ME.md)) | Uma segunda pessoa rotular os casos |
| **A prova ainda aceita frase que não devia** | "O gás dura esse dia" valeu como gás que dá conta, em uma de 63 conversas. Essa frase foi corrigida, mas ela apareceu por acaso: outras devem existir | Mais conversas reais, e cada fato gravado errado vira caso em `test_proof.py` |
| **Recusa dura indevida** | A segunda leitura só cobre três recusas. Onde as regras não acharam um "sim", a recusa é dura, e deixar o modelo decidir ali seria deixar o modelo criar um aceite | As duas frases que a bateria mostrou não são mais recusadas, com teste. "Hoje acendem só 2 bocas" passa pelas regras. "Coloca a marmita por R$ 14,90" também, e com "acho bom" ao lado vai para a segunda leitura ([decisão 27](decisoes.md#27-os-últimos-ajustes-depois-de-ler-cada-falha)). A [bateria no código final](../evals/results/bateria-no-codigo-final/LEIA-ME.md) mostrou outra: "Acho um preço justo para o pote de bolo", corrigida no `da5c1d3`. A [bateria nesse commit](../evals/results/bateria-no-da5c1d3/LEIA-ME.md) mostrou mais uma: o preço escolhido, com a conta da embalagem e do gás deixada para depois. Corrigida no `4d3d1bf`, com teste |
| **A segunda leitura foi ajustada nas mesmas frases em que foi medida** | As instruções mudaram duas vezes depois de ver o resultado das 48 primeiras frases. Depois entraram mais 21, até 69. Com 65 frases a instrução falhou nos três modelos e ganhou regras para plano e para dúvida. Os rótulos das frases não mudaram | Um segundo conjunto de frases, escrito por outra pessoa e nunca usado para ajustar |
| **Uma parte da trava deixou de ser determinística** | A segunda leitura é um modelo. Ela só levanta recusa, é registrada em `verifier.jsonl` e se desliga com `SABOR_VERIFIER=off` | Rodar a calibração a cada troca de modelo |
| **Os cenários separados têm o mesmo autor dos outros** | Sete cenários, escritos por quem escreveu o agente, e dois com defeito. Depois de lidos, deixam de ser separados para qualquer ajuste futuro | Cenários escritos por outra pessoa, de preferência com falas de clientes reais |
| **Sonnet, Haiku e a versão só com prompt têm uma conversa por cenário** | Tempo de bateria | `--k 3` nos três, e a versão só com prompt também nos 14 de desenvolvimento |
| **O vídeo não tem narração** | Só quem entrega pode narrar | Gravar a voz sobre o vídeo, com o roteiro de [demo.md](demo.md) |
| **Não há rastros de uso real** | O agente não foi usado por uma cliente de verdade | O plugin oficial `langfuse` está documentado em [avaliacao.md](avaliacao.md#rastro-ao-vivo-pelo-plugin-oficial). Em 23 de dezembro quatro conversas de teste chegaram ao Langfuse local. Ligar quando houver uso, com a decisão do que mascarar |
| **Lacunas achadas em 22 de dezembro** | Vieram depois desta revisão: quatro casos de linguagem e despensa, "bocas" gravado como o número que ela usa e não o que o fogão tem, e o código final com poucas conversas reais | Lista em [guardrails.md](guardrails.md#casos-difíceis-fechados-em-22-de-dezembro) e em [casos-dificeis](../evals/results/casos-dificeis/LEIA-ME.md). O cenário 10, corrigido depois dela, rodou de novo e passou na [bateria final](../evals/results/bateria-final/LEIA-ME.md) |
| **Achados de prioridade média e baixa** | Nenhum deixa ela comprar para um prato que não consegue fazer | Tabelas em [Achados não corrigidos](#achados-não-corrigidos) |
