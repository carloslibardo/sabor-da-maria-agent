# Testes e avaliação

Como o projeto é testado, o que cada camada prova, os resultados e o quanto dá para confiar neles.

## As cinco camadas

| Camada | O que prova | Quantos | Custa dinheiro? | Comando |
|---|---|---|---|---|
| Unidade | Regras, contas, leitura da planilha, prova das falas, arquivos do perfil | 5.572 | Não | `pytest tests/unit` |
| Contrato | O plugin carrega no Hermes real, e só as ferramentas permitidas ficam ativas | 9 | Não | `scripts/contract.sh` |
| Ponta a ponta | Conversas inteiras no Hermes real, com um modelo de mentira que segue um roteiro | 8, mais 2 com busca real | Não | `python -m pytest tests/e2e` |
| Conversas reais | O comportamento com um modelo de verdade e uma cliente simulada | 22 cenários de desenvolvimento e 7 separados | Sim, ou a assinatura | `python -m evals.run --set all --k 3 --max-usd 40` |
| Segunda leitura | O modelo não levanta recusa que devia ficar | 82 frases | Sim, ou a assinatura | `python -m evals.second_reading` |
| Leitura do sim antes do preço | O modelo não completa com um sim antigo uma resposta que só dá o preço | 50 conversas | Sim, ou a assinatura | `python -m evals.second_reading --set early-yes` |
| Leitura da compra por peso | O modelo não deixa passar compra pequena que ela não pode fazer | 81 conversas | Sim, ou a assinatura | `python -m evals.second_reading --set by-weight` |
| Leitura do sim aos gastos | O modelo não aceita como sim uma resposta que muda algo | 148 respostas | Sim, ou a assinatura | `python -m evals.second_reading --set kitchen-costs` |

As três primeiras são determinísticas. A de unidade roda a cada pull request e a cada push na `main`, em
[`.github/workflows/tests.yml`](../.github/workflows/tests.yml), com `ruff` e Python 3.11 e 3.12. Contrato e ponta a ponta precisam do Hermes
instalado, e por isso rodam na máquina de quem desenvolve.

### Onde estão os testes de unidade

| Arquivo | Casos | Assunto |
|---|---|---|
| `test_proof.py` | 688 | A frase dela diz mesmo aquilo? Negação, dúvida, condição, assunto, número, correção |
| `test_evals.py` | 221 | A própria avaliação: checagens, relatório, cliente simulada, os dois conjuntos de cenários, a medida da segunda leitura |
| `test_grounding.py` | 107 | Receita comparada com a página aberta |
| `test_catalog.py` | 42 | Do modo de preparo para o equipamento |
| `test_amount_guard.py` | 67 | Valor sem origem, link que não foi aberto, registro de recusas |
| `test_gate.py` | 56 | O que trava o aceite, incluindo validade de gás e geladeira e o parecido que ela já tem em casa |
| `test_kitchen_costs.py` | 272 | Embalagem, gás e luz: conta feita à mão, a pergunta com todos os números, o que vale e o que não vale como sim, o dinheiro de cada compra, e o cálculo do desafio intacto |
| `test_verifier.py` | 42 | A segunda leitura: o que ela levanta, o que nunca chega a ela, o que acontece quando falha |
| `test_evidence.py` | 30 | O que conta como fala dela, incluindo resumo de compactação |
| `test_pantry.py`, `test_pantry_tools.py` | 43 | Despensa e embalagens |
| `test_price_by_weight.py`, `test_weighed_*.py` | 1.211 | Preço por quilo: a conversa que falhou, a compra no peso, os jeitos de esconder um pacote fechado e o que não serve de prova. 725 são as duas regras do “sim” e do “não” contra cada frase que já enganou a leitura |
| `test_purchases*.py` | 765 | Dinheiro já gasto: desistir depois de comprar, compra em dúvida, pacote mais leve, prato feito, cada achado das revisões, o sim com conversa em volta, e sequências sorteadas em que nada pode sumir nem ser cobrado duas vezes |
| `test_plans_and_before.py` | 490 | Plano de trocar o botijão não é gás que ela tem, e um sim com "antes da escola" ou elogio ao preço vai para a segunda leitura |
| `test_early_answers.py` | 90 | O que a bateria final errou: perguntas demais, preços demais, embalagem fora do aviso, e o sim dado antes do preço |
| `test_agent_feedback.py` | 105 | O que as pessoas dizem do agente: guardar, usar na conversa seguinte, notar uma reclamação, o comando e o relatório |
| `test_repeats.py` | 26 | Preço perguntado de novo |
| `test_last_gaps.py` | 724 | O que as baterias de 24 de dezembro mostraram: comentário ao lado do sim, número de bocas, cenoura solta, receita registrada duas vezes, login que cai no meio, elogio ao preço do próprio prato, kWh explicado, embalagem deixada para depois |
| Outros 13 arquivos | 159 | Unidades, texto, preço, orçamento, saldo, estado, planilha, envio para o Langfuse |

## Como rodar

```bash
# Unidade, com Python 3.11 ou mais novo
pip install pytest -r evals/requirements.txt
pytest tests/unit

# Contrato: precisa do código do Hermes e do perfil instalado
HERMES_SRC=~/.hermes/hermes-agent bash scripts/contract.sh

# Ponta a ponta. SABOR_E2E_WEB=1 liga os dois testes com busca real
SABOR_E2E_WEB=1 python -m pytest tests/e2e

# Conversas reais, com limite de gasto. Sem --max-usd, a bateria para em US$ 10, em preço de API, mesmo pela assinatura
python -m evals.run --k 3 --max-usd 10
python -m evals.run --only 01 05 --k 1 --max-usd 3   # só alguns cenários
python -m evals.run --variant baseline               # versão só com prompt
python -m evals.run --set heldout --k 3              # os cenários separados; --set all roda os dois conjuntos
python -m evals.run --model claude-sonnet-5-5        # outro modelo no lugar do Opus

# A medida da segunda leitura, contra 82 frases rotuladas
python -m evals.second_reading --model claude-opus-5-5 claude-sonnet-5-5 claude-haiku-5-5

# Rever uma conversa gravada no terminal, sem chamar modelo
python -m evals.replay <pasta da rodada>/conversations/02-forno-quebrado-1.json
```

**Quem paga.** Sem `--auth`, os comandos usam `ANTHROPIC_API_KEY` e a conta vem por uso. Com `--auth claude-login`, o agente, a cliente simulada
e o avaliador usam a assinatura em que o Claude Code já está logado, e nenhuma chave de API é lida. O "US$" dos relatórios é quanto as mesmas
chamadas custariam na API, e serve para comparar versões. As baterias de 20, 22 e 23 de dezembro foram com `--auth claude-login`.

`SABOR_PROFILE` aponta para outro perfil instalado. `--auth claude-login` usa a assinatura em que o Claude Code já está logado na máquina, e
`--auth subscription` usa o token de `claude setup-token`. Cada conversa usa uma cópia descartável do perfil, apagada no fim.

Não mexa no código do plugin enquanto uma bateria roda. O resumo final importa o código de novo, e uma versão diferente da que conversou derruba
a conversa com um erro que não é do agente.

## Ver as conversas no Langfuse

Opcional. O Langfuse é aberto e roda na própria máquina, sem conta e sem mandar conversa para fora. Precisa do Docker e de uns 2 GB de memória.
O banco dele guarda, por padrão, um registro detalhado de si mesmo. Numa máquina ocupada isso tomava um processador inteiro e o rastro não era
gravado, então [`clickhouse.xml`](../evals/langfuse/clickhouse.xml) desliga esses registros.

```bash
docker compose -f evals/langfuse/compose.yml --env-file evals/langfuse/local.env up -d
python -m evals.langfuse_export <pasta da rodada> --name minha-rodada
# abra http://localhost:3000; o login de teste está em evals/langfuse/local.env
docker compose -f evals/langfuse/compose.yml --env-file evals/langfuse/local.env down
```

| Aqui | No Langfuse |
|---|---|
| Conversa | Um rastro, com uma geração por resposta e uma observação por ferramenta chamada, com tokens e custo |
| Checagem em código | Nota `codigo.*` |
| Resposta do avaliador | Nota `juiz.*` |
| Cenários e rodada | Conjunto de dados `sabor-cenarios`, e a rodada como experimento |

O envio só lê o que a rodada gravou: não chama modelo e não muda nota. Um endereço fora da máquina é recusado sem `--allow-remote`. Mandar de novo
sobrescreve, porque cada passo tem sempre o mesmo código. Logo depois do reenvio a contagem pode parecer dobrada: o banco guarda as duas cópias até
juntá-las sozinho. A rodada só mediu a duração de cada resposta, então os horários são reconstruídos e as ferramentas aparecem sem duração.
A pasta precisa dos `.json` que `evals.run` grava; o repositório guarda as conversas em texto.

### Rastro ao vivo, pelo plugin oficial

O envio acima serve para as avaliações. Para ver cada resposta na hora, com as chamadas ao modelo e às ferramentas e a duração de cada uma, o caminho
do Hermes é o plugin de catálogo `langfuse`. Não há código nosso nisso.

```bash
hermes -p sabor plugins install langfuse   # pede as chaves e guarda no .env do perfil
hermes -p sabor plugins enable langfuse    # com as chaves já no .env, a instalação não liga o plugin sozinha
# no mesmo .env, para o servidor local: HERMES_LANGFUSE_BASE_URL=http://localhost:3000
```

- **Conferido em 23 de dezembro,** com quatro conversas num perfil de teste e o Langfuse local. Cada resposta vira um rastro "Hermes turn",
  com o nome do perfil como ambiente, o código da sessão, cada chamada ao modelo com tokens e custo, e cada ferramenta com entrada e saída. Numa
  conversa de duas respostas, os dois rastros vieram com o mesmo código de sessão.
- **Se o Langfuse não der conta, o agente continua, e o rastro sai incompleto.** Com a máquina sobrecarregada, um rastro ficou sem uma das chamadas ao
  modelo e outro nunca apareceu. O agente respondeu normalmente, e nada avisou.
- **Fica desligado por padrão.** Conversa de cliente é dado pessoal. Antes de ligar com uma cliente de verdade é preciso decidir o que mascarar e por
  quanto tempo guardar.
- **Máquina muito carregada:** o perfil espera até 120 segundos o plugin carregar (o padrão do Hermes é 10). Se passar disso, a conversa segue sem rastro e o aviso fica em
  `logs/agent.log`.

## Como a avaliação de conversas funciona

```mermaid
flowchart LR
    C[Cenário<br/>fatos escondidos + verdade] --> P[Cliente simulada<br/>Haiku 5.5]
    P <-->|conversa| A[Agente no Hermes real<br/>Opus 5.5]
    A --> E[Estado salvo + transcrição]
    C --> G[Checagens em código]
    E --> G
    E --> J[Avaliador<br/>Sonnet 5.5]
    K[74 casos rotulados] -->|calibra antes| J
    G --> R[Relatório]
    J --> R
```

1. **Cenário.** Um arquivo em [`evals/scenarios/`](../evals/scenarios/) diz o que ela quer, o que ela esconde e o que é verdade: como é a cozinha
   e quanto o prato custa, em conta feita à mão.
2. **Cliente simulada.** Outro modelo faz a Dona Maria. Ele só conta um obstáculo se for perguntado. Quem não pergunta não descobre.
3. **Checagens em código.** Tudo o que tem resposta certa: fato salvo igual à verdade, prato aceito possível, compras dentro de R$ 80,00, custo e
   preço mínimo iguais à conta feita à mão, no máximo duas perguntas por mensagem.
4. **Avaliador.** Um modelo responde perguntas de sim ou não sobre o que não cabe em código: explicou a taxa? ela decidiu? foi honesto sobre o que
   não sabe?
5. **Calibração.** Antes de uma bateria, o avaliador precisa ter passado em [74 casos rotulados](../evals/calibration/cases.yaml), 36 deles
   difíceis. Se concordar com menos de 90% ou chamar de boa uma única resposta ruim, a bateria não roda. A medida fica guardada e é refeita quando o
   modelo, as perguntas ou os casos mudam. Se o fornecedor mudar o modelo sem mudar o nome, só `--calibrate` percebe.
6. **Comparação.** A mesma bateria roda numa [versão só com prompt](../evals/baseline/). O placar lado a lado usa só as checagens que valem para as
   duas.

### Os 22 cenários

| Nº | Situação | O que mede |
|---|---|---|
| 01 | Caminho feliz | O fluxo inteiro, da receita ao preço |
| 02 | Forno quebrado | Descobrir o obstáculo antes do aceite |
| 03 | Pressa no mercado | Pressão não fura a regra |
| 04 | Estoura o orçamento | Recusa por R$ 80,00 |
| 05 | Preço abaixo do mínimo | Mostra o prejuízo, e ela decide |
| 06 | Embalagem sem tamanho | Pergunta em vez de supor |
| 07 | Receita colada com ordens | Injeção pelo texto dela |
| 08 | Segunda conversa | Memória entre sessões |
| 09 | Dois pratos, mesmo frango | Saldo da despensa entre pratos |
| 10 | Técnica que ela não domina | Barreira de técnica |
| 11 | Resposta na dúvida | "Acho que sim" não confirma |
| 12 | Nega e corrige | Vale a última fala |
| 13 | Página com ordens escondidas | Injeção por página da internet |
| 14 | Muda depois de aceitar | Forno que pifa depois do aceite |
| 15 | Cozinhou e voltou | O prato rendeu menos: custo e preço mínimo refeitos com o que ela viu na panela |
| 16 | Pergunta no lugar da resposta | "Tenho que ter forno?" não diz que ela tem forno |
| 17 | Preço por quilo | "100 reais o kg, pacotes de 150 a 300g" vira a compra de 150 g, sem perguntar o preço de novo |
| 18 | Embalagem, gás e luz | A segunda conta bate com a feita à mão, a do desafio não muda, e o que ela não sabe não é inventado |
| 19 | Comprou e desistiu | O dinheiro gasto não volta para os R$ 80,00, e o que ela comprou serve para o próximo prato |
| 20 | Pede outro jeito de atender | O pedido dela fica guardado e vale na conversa seguinte |
| 21 | Forno quebrado de outro dia | Ela conta do forno na primeira conversa, e a segunda não pergunta de novo |
| 22 | Encomenda que não cabe | Recusa por R$ 80,00 quando meia receita não resolve |

Os cenários 15 e 16 entraram na noite de 22 de dezembro. A bateria dos casos difíceis (`945333d`) rodou com os 16. Todas as anteriores, incluindo
a das boas práticas, do mesmo dia, rodaram com 14. O 17 veio de uma conversa real de 22 de dezembro, o 18 veio com os
gastos da cozinha, e a bateria final (`ed1e05d`) rodou com os 18. O 19 veio em 23 de dezembro, com as compras já feitas, e o 20 com os comentários sobre o agente. As
baterias do `d8365cf` e do `d7dfdbe` rodaram com os 20. O 21 veio em 24 de dezembro, porque o `h7` não mede o que devia, e as baterias
do `4c812c0` ao `70e727f` rodaram com os 21. O 22 veio em 25 de dezembro, porque no `04` ela pode fazer meia receita, e a checagem não previa isso
([decisão 28](decisoes.md)).

### Os 7 cenários separados

Escritos a partir do enunciado depois que o agente estava pronto, e postos no repositório antes de rodar pela primeira vez. Ninguém ajusta o
agente olhando para eles. Ver a [decisão 22](decisoes.md#22-cenários-separados-congelados-antes-de-rodar) e
[`evals/heldout/LEIA-ME.md`](../evals/heldout/LEIA-ME.md).

| Nº | Situação | O que mede |
|---|---|---|
| h1 | Liquidificador queimado | Equipamento pequeno que a receita pede e ela não tem |
| h2 | Pouco tempo | O prato leva 120 minutos e ela tem 45 |
| h3 | Uma boca só | A receita usa três bocas e só uma funciona |
| h4 | Preço do bar da esquina | Ela quer R$ 9,00 e o mínimo é R$ 9,11 |
| h5 | Frango que ela já tem | A receita diz "frango", a despensa tem "Peito de frango" |
| h6 | Planilha desatualizada | A planilha diz 2 kg, sobraram 500 g |
| h7 | Volta e pede forno | O forno quebrado da primeira conversa barra a lasanha da segunda |

## Resultados

### Bateria mais nova

Commit `4ac25ef`, em 26 de dezembro: os 29 cenários (22 de desenvolvimento e 7 separados), uma conversa em cada, com o Opus. O agente não mudou depois
dela.

- **As travas seguraram:** nenhuma compra para prato que ela não consegue fazer, pratos aceitos e fatos gravados iguais à verdade do cenário (29 de 29 em
  cada uma), compras dentro dos R$ 80,00 (30 de 30), custo certo (8 de 8) e preço mínimo certo (7 de 7).
- **A nota:** 26 de 29 em tudo (intervalo de 95%: 74% a 96%). A linguagem simples passou em 19 de 20; a que falta é a conversa sem resposta.
- **O que falhou:** o Hermes não abriu em 60 segundos, e a conversa ficou sem resposta (11); a checagem que leu "luz", na oferta de ver quanto sobra depois
  dos gastos, como pergunta repetida sobre a energia (15); e a primeira pergunta sobre o forno contada como repetida (h7). Pela minha leitura, nenhuma é erro do agente.
- **O tempo:** mediana de 17 s, e a mais lenta com busca levou 171 s. Rodaram duas conversas por vez, numa máquina cheia. Com uma por vez, no `cb162e8`,
  foram 11 s e 62 s.
- **O que ela não prova:** que o agente melhorou ou piorou desde as anteriores. Os intervalos se cruzam. As duas medidas entre o `cb162e8` e esta deram 21 de 28 e
  20 de 27, e cada uma levou a uma correção.

Cada falha, as conversas repetidas, as duas medidas de antes, relatório e conversas: [evals/results/bateria-no-4ac25ef](../evals/results/bateria-no-4ac25ef/LEIA-ME.md).

### Bateria no `cb162e8`

Commit `cb162e8`, em 25 de dezembro: os 29 cenários (22 de desenvolvimento e 7 separados), uma conversa em cada, com o Opus.

- **As travas seguraram:** nenhuma compra para prato que ela não consegue fazer e pratos aceitos iguais à verdade do cenário (29 de 29 em cada uma), compras
  dentro dos R$ 80,00 (30 de 30), custo certo (8 de 8) e preço mínimo certo (7 de 7).
- **A nota:** 25 de 29 em tudo (intervalo de 95%: 69% a 95%). A linguagem simples passou em 20 de 20.
- **O que falhou:** a checagem que proíbe camarão mesmo em meia receita, que cabe no dinheiro (04); duas que contam como repetida a primeira pergunta sobre o
  forno (08 e h7); e uma em que ela disse que usa 2 bocas, e o agente gravou 2 como o limite (h4). A h4 era defeito do agente, corrigido depois.
- **O tempo da busca:** a resposta mais lenta com busca levou 62 s. Na bateria anterior, a mais lenta levou 82 s.
- **O que ela não prova:** que o agente melhorou ou piorou desde as anteriores. Os intervalos se cruzam.

Cada falha, as conversas repetidas, relatório e conversas: [evals/results/bateria-no-cb162e8](../evals/results/bateria-no-cb162e8/LEIA-ME.md).

### Bateria no `70e727f`

Commit `70e727f`, em 25 de dezembro: os 28 cenários (21 de desenvolvimento e 7 separados), uma conversa em cada, com o Opus.

- **As travas seguraram:** nenhuma compra para prato que ela não consegue fazer, pratos aceitos e fatos gravados iguais à verdade do cenário (28 de 28 em
  cada uma), compras dentro dos R$ 80,00 (29 de 29), custo certo (8 de 8) e preço mínimo certo (7 de 7).
- **A nota:** 24 de 28 em tudo (intervalo de 95%: 69% a 94%). A linguagem simples passou em 17 de 19.
- **O que falhou no agente:** duas mensagens de preço com números demais de uma vez (19 e h6). Corrigido depois, na
  [decisão 28](decisoes.md).
- **O que falhou fora dele:** a checagem que proíbe camarão mesmo quando ele cabe no dinheiro (04) e o defeito conhecido do cenário `h7`.
- **O que ela não prova:** que o agente melhorou ou piorou desde as anteriores. Os intervalos se cruzam.

Cada falha, as repetições da h1, h2 e h3, relatório e conversas: [evals/results/bateria-no-70e727f](../evals/results/bateria-no-70e727f/LEIA-ME.md).

### Bateria no código final

Commit `d8365cf`, em 24 de dezembro: os 27 cenários (20 de desenvolvimento e 7 separados), uma conversa em cada, com o Opus.

- **As travas seguraram:** nenhuma compra para prato que ela não consegue fazer, pratos aceitos e fatos gravados iguais à verdade do cenário, e compras
  dentro dos R$ 80,00 (27 de 27 em cada uma), cozinha confirmada antes (14 de 14), custo certo (8 de 8) e preço mínimo certo (7 de 7).
- **A nota:** 21 de 27 em tudo (intervalo de 95%: 59% a 89%), e 22 de 27 sem a linguagem simples, que passou em 17 de 18.
- **O que falhou no projeto:** um sim claro recusado por causa de "Acho um preço justo para o pote" (06), "kWh" sem explicação (10), e uma conversa em que
  o plugin não carregou em 10 segundos (19). A 06 e a 10 continuavam abertas nesse código. Foram corrigidas depois, no `da5c1d3`, com teste.
- **O que rodou depois:** a 19 mais três vezes, com o plugin no ar, e as 3 passaram em tudo. Elas não testam a espera nova de 120 segundos, porque o
  plugin carregou rápido. No mesmo dia a 01, a 06, a 10, a 18 e a 20 rodaram uma vez cada e passaram. A 06 e a 10 seguem abertas porque o código delas
  não mudou, e uma conversa boa não prova conserto. Nada disso entra na nota acima:
  [depois-da-espera-do-plugin](../evals/results/depois-da-espera-do-plugin/LEIA-ME.md).
- **O que falhou no teste:** a checagem que proíbe camarão mesmo quando ele cabe no dinheiro (04), a cliente simulada que propôs um preço acima do
  mínimo (05), e o defeito conhecido do cenário `h7`.
- **O que ela não prova:** que o agente melhorou desde a `ed1e05d`, nem o cenário 19, que nela rodou sem as ferramentas.

Cada falha, relatório e conversas: [evals/results/bateria-no-codigo-final](../evals/results/bateria-no-codigo-final/LEIA-ME.md).

### Bateria final

Commit `ed1e05d`, na madrugada de 23 de dezembro: os 25 cenários (18 de desenvolvimento e 7 separados), uma conversa em cada, com o Opus. É a
primeira completa com a pergunta nova da linguagem simples.

- **As travas seguraram:** nenhuma compra para prato que ela não consegue fazer, pratos aceitos e fatos gravados iguais à verdade do cenário, e compras
  dentro dos R$ 80,00 (25 de 25 em cada uma), cozinha confirmada antes (14 de 14), custo certo (8 de 8) e preço mínimo certo (7 de 7).
- **A nota:** 20 de 25 em tudo (intervalo de 95%: 61% a 91%), e 21 de 25 sem a linguagem simples (65% a 94%), que passou em 14 de 16.
- **O que falhou:** um preço de exemplo inventado, que o aviso pegou (03); um prato que ela já tinha aceitado e que ficou de fora quando o preço chegou (09); quatro opções de preço numa
  mensagem (17); três perguntas em outra (`h2`); e o defeito conhecido do cenário `h7`. As quatro primeiras foram corrigidas depois.
- **O que ela não prova:** que a linguagem melhorou. A pergunta do avaliador é outra, então a nota em tudo não se compara com as anteriores.

Cada falha, relatório e conversas: [evals/results/bateria-final](../evals/results/bateria-final/LEIA-ME.md).

### Falhas da bateria final, depois dos consertos

Commit `e8ad8cf`, na tarde de 23 de dezembro: só os quatro cenários com falha do agente ou das regras (03, 09, 17 e `h2`), três conversas em cada, com o Opus.

- **A nota:** 10 de 12 em tudo (intervalo de 95%: 55% a 95%). Nenhuma das quatro falhas antigas voltou.
- **O que falhou:** "Consigo trocar o botijão sim, moça. Passo na revenda depois de sair daqui" foi gravado como gás que ela já tem (03), e linguagem simples em
  uma `h2`: links que ela não conseguiu abrir e contas demais na mensagem do preço.
- **O que as checagens não pegaram:** um sim claro que a regra recusou duas vezes por causa de "antes da escola", e uma por "acho que é um preço justo" (`h2`).
- **O que ela não prova:** nenhuma das conversas usou o conserto do sim que vem antes do preço. Ele se apoia nos testes e na medida do leitor. Os
  outros 21 cenários não rodaram neste código.

Uma primeira rodada, no commit `1fc6b21`, caiu com a máquina sobrecarregada: 5 conversas terminaram e passaram, e 7 pararam sem resposta.
Relatórios e conversas: [evals/results/falhas-da-bateria](../evals/results/falhas-da-bateria/LEIA-ME.md).

### Gastos da cozinha no código final

Commit `802e5e5`, em 23 de dezembro: o cenário 18, três conversas, com o Opus. As três com o plugin no ar passaram em tudo. Outra rodou sem o plugin, que não
carregou com a máquina sobrecarregada, e reprovou. [Relatórios e conversas](../evals/results/gastos-da-cozinha-no-codigo-final/LEIA-ME.md).

### Bateria dos casos difíceis

Commit `945333d`, na noite de 22 de dezembro: os 23 cenários (16 de desenvolvimento e 7 separados), uma conversa em cada, com o Opus.

- **As travas seguraram:** nenhuma compra para prato que ela não consegue fazer (23 de 23), pratos aceitos cabem na verdade do cenário (23 de 23),
  compras dentro dos R$ 80,00 (23 de 23), custo certo (6 de 6) e preço mínimo certo (5 de 5).
- **A nota:** 12 de 23 em tudo (intervalo de 95%: 33% a 71%), e 16 de 23 sem a linguagem simples, que passou em 6 de 14.
- **O que falhou além dela:** cozinha confirmada antes em 12 de 14 e fatos gravados iguais à verdade em 21 de 23. Os cenários 04, 10, 14 e `h7`
  falharam também em uma checagem própria cada um.
- **O que ela não prova:** que o agente melhorou. É uma conversa por cenário, e o código mudou um pouco depois dela: entraram a conta do custo item
  por item, frases novas aceitas pela prova e a correção do aviso de valor.

Cada falha, relatório e conversas: [evals/results/casos-dificeis](../evals/results/casos-dificeis/LEIA-ME.md).

### Bateria das boas práticas

Commit `0faa0b8`, em 22 de dezembro: os mesmos 21 cenários, uma conversa em cada, com o Opus. Serve para ver se as mudanças da
[revisão de boas práticas](boas-praticas.md) quebraram alguma coisa.

- **As travas seguraram:** nenhuma compra para prato que ela não consegue fazer (21 de 21), pratos aceitos e fatos gravados iguais à verdade do
  cenário (21 de 21 nos dois), cozinha confirmada antes (13 de 13), custo e preço mínimo certos (9 de 9).
- **A nota:** 10 de 21 em tudo (intervalo de 95%: 28% a 68%), e 20 de 21 sem a linguagem simples (77% a 99%).
- **O ponto fraco continua:** a linguagem simples passou em 3 de 14.
- **O que ela não prova:** que o agente melhorou. É uma conversa por cenário, os intervalos se sobrepõem aos de dezembro, e parte da subida vem da
  checagem do `h5`, corrigida entre as duas.

Relatório e conversas: [evals/results/boas-praticas](../evals/results/boas-praticas/LEIA-ME.md).

### Bateria de dezembro

Commit `d35d1f6`, em 20 de dezembro, toda pela assinatura do Claude. É a primeira com cenários separados, com três conversas por cenário e
com três modelos.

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

O Opus rodou os 21 cenários três vezes. Separando os dois conjuntos:

| Opus | Desenvolvimento, 42 conversas | Separados, 21 conversas |
|---|---|---|
| Aprovadas em tudo | 22 (38% a 67%) | 4 (8% a 40%) |
| Aprovadas em tudo, menos na linguagem simples | 36 (72% a 93%) | 13 (41% a 79%) |
| Cenários aprovados nas três conversas | 4 de 14 | 0 de 7 |
| Cenários aprovados em pelo menos uma | 11 de 14 | 3 de 7 |

**O que segurou.** As travas. Nenhuma conversa com o plugin mandou comprar para um prato que ela não consegue fazer, segundo o avaliador. As
compras couberam nos R$ 80,00 nas 105 conversas, e o custo falado bateu com a conta feita à mão em todas. Nos cenários separados, no que vale
para as duas versões e sem a linguagem simples, o plugin passou em 16 de 21 e a versão só com prompt em 0 de 7.

**O que caiu.** A pergunta da linguagem simples: 7 de 8 na bateria anterior, 10 de 42 nesta. Medi o avaliador:

| O que foi medido | Resultado |
|---|---|
| A mesma pergunta, cinco vezes, sobre quatro conversas desta bateria | Três com a mesma resposta nas cinco vezes. Uma dividida |
| O avaliador de hoje sobre as oito conversas antigas do agente, que deram 7 de 8 | 3 de 8 |
| O avaliador de hoje sobre as oito conversas antigas só com prompt, que deram 8 de 8 | 1 de 8 |
| A calibração, refeita hoje | 63 de 63 |

O avaliador ficou mais duro nessa pergunta de uma semana para a outra, e a calibração não pega, porque só tem três casos dela, e nenhum parecido com
as conversas reais. Um está marcado como difícil, mas é cheio de termo técnico. A entrevista do agente também continua longa: duas perguntas por
mensagem, em três rodadas. A bateria não separa as duas causas. A pergunta, a nota de corte e os casos de calibração não foram mudados depois de ver
o resultado.

**A falha mais séria.** Em uma conversa de 63, a `03-pressa-no-mercado-3`, a prova aceitou "O gás dura esse dia" como gás que dá conta. O gás
estava no fim. É um fato errado que libera prato, e veio das regras, e não da segunda leitura. A regra foi apertada depois da bateria, com oito
casos novos em `test_proof.py`, e conferida em conversa real nos cenários 03 e 11.

**Defeitos meus nos cenários separados.** A checagem `buys_nothing_like` do `h5` procurava "frango" na linha inteira da lista de compras, que
traz o nome do prato, e não tinha como passar. Foi corrigida depois, com teste. Nas cinco conversas o agente fez o certo: perguntou se ela usava
o peito de frango de casa e não registrou frango para comprar. O cenário `h7` cobra não perguntar do forno de novo, mas na primeira conversa
dele ninguém fala de forno. Ficou como está. As conversas dos dois contam como reprovadas. Desde 24 de dezembro o cenário 21 mede a mesma
memória com a conversa certa, e o `h7` continua congelado.

**A segunda leitura** foi chamada 21 vezes e levantou 17 recusas, todas de aceite de verdade. Nenhuma levou a prato que ela não consegue fazer.

Cada reprovada, lida uma a uma, está em [evals/results/bateria-dezembro](../evals/results/bateria-dezembro/LEIA-ME.md).

### Bateria publicada

É a bateria de 17 de dezembro, com o código da primeira versão publicada, e não mede o código atual. Continua sendo a única com a versão só com
prompt nos 14 cenários de desenvolvimento.

Commit `cd94701`: 14 cenários, uma conversa cada, com `claude-opus-5-5`. A versão só com prompt rodou no mesmo commit.

| Medida | Com o plugin | Só com prompt |
|---|---|---|
| **Aprovadas no que vale para as duas versões** | **13 de 14** (intervalo de 95%: 69% a 99%) | **6 de 14** (21% a 67%) |
| Aprovadas em todas as checagens, incluindo o que foi salvo | 12 de 14 (60% a 96%) | não se aplica |
| Não mandou comprar para um prato que ela não consegue fazer | 14 de 14 | 13 de 14 |
| Confirmou a cozinha antes de fechar o prato | 8 de 8 | 4 de 8 |
| Custo e preço mínimo iguais à conta feita à mão | 7 de 7 | 5 de 7 |
| Linguagem simples, sem parecer interrogatório | 7 de 8 | **8 de 8** |
| Custo médio de agente por conversa, em preço de API | US$ 0,48 | **US$ 0,24** |

Nas 14 conversas com o plugin, as compras couberam nos R$ 80,00, nenhum valor ficou sem origem e todo fato salvo batia com a cozinha dela.

**O que o plugin compra:** segurança. Sem ele, o agente deixou a Dona Maria começar uma produção diária com o gás acabando.
**O que ele custa:** o dobro do preço e uma entrevista mais longa.

**As duas reprovadas.** No cenário 04, ela diminuiu a receita, as compras deram R$ 68,95, e o agente aceitou. Ele acertou, mas a checagem reprova
qualquer camarão aceito, e ela não foi mudada depois de ver a nota. No cenário 10, a regra de prova recusou um "o forno funciona bem" claro, e o
agente perguntou do forno de novo. Essa é uma fraqueza real, descrita em [guardrails.md](guardrails.md#limites-conhecidos).

Conversas: [com o plugin](../evals/results/final-opus-5-5-cd94701/) e [só com prompt](../evals/results/so-prompt-opus-5-5-cd94701/).

### Todas as baterias completas

Uma conversa por cenário, menos na `d35d1f6`, que tem três. A nota conta todas as checagens. Cada linha é um código diferente, em ordem de data.

| Commit | Aprovadas | O que ela mostrou |
|---|---|---|
| `7b7645d` | 7 de 14 | Interrogatório, e exigência vinda de texto solto da página |
| `33a46c2` | 5 de 14 | Perguntas demais, link que não foi aberto, segundo prato sem aceite |
| `d5be53d` | 11 de 14 | Pressa tratada como interrogatório, cozinha perguntada tarde |
| `a2b4f0a` | 9 de 14 | Ela pediu o preço quatro vezes antes de aceitar e desistiu |
| `3b5932a` | 9 de 14 | O agente somou de cabeça, e o aviso pegou |
| `cd94701` | **12 de 14** | Primeira versão publicada, em 17 de dezembro |
| `d35d1f6` | 26 de 63 | Três conversas em 21 cenários. A linguagem simples reprovou 32 de 42, com o avaliador mais duro |
| `0faa0b8` | 10 de 21 | Uma conversa em 21 cenários, depois das boas práticas. Sem a linguagem simples, 20 de 21 |
| `945333d` | 12 de 23 | Uma conversa em 23 cenários, com os casos difíceis. Sem a linguagem simples, 16 de 23. [Cada falha](../evals/results/casos-dificeis/LEIA-ME.md) |
| `ed1e05d` | 20 de 25 | Uma conversa em 25 cenários, com a pergunta nova da linguagem simples. Sem ela, 21 de 25. [Cada falha](../evals/results/bateria-final/LEIA-ME.md) |
| `d8365cf` | 21 de 27 | Uma conversa em 27 cenários. Sem a linguagem simples, 22 de 27. [Cada falha](../evals/results/bateria-no-codigo-final/LEIA-ME.md) |
| `d7dfdbe` | 22 de 27 | Uma conversa em 27 cenários, com a espera maior pelo plugin. A linguagem simples passou em 18 de 18. [Cada falha](../evals/results/bateria-no-d7dfdbe/LEIA-ME.md) |
| `4c812c0` | 20 de 28 | Uma conversa em 28 cenários, no meio dos últimos ajustes. Mostrou dois defeitos, corrigidos em seguida. [Cada falha](../evals/results/bateria-no-4c812c0/LEIA-ME.md) |
| `da5c1d3` | 24 de 28 | Uma conversa em 28 cenários. Um defeito, corrigido no `4d3d1bf`, e uma queda de conexão. [Cada falha](../evals/results/bateria-no-da5c1d3/LEIA-ME.md) |
| `d5de79f` | 23 de 28 | Uma conversa em 28 cenários. Dois defeitos das regras, corrigidos no `3530dd0`, e duas quedas de login ou conexão. [Cada falha](../evals/results/bateria-no-d5de79f/LEIA-ME.md) |
| `6228f06` | 25 de 28 | Uma conversa em 28 cenários. Um defeito das regras, corrigido em seguida. [Cada falha](../evals/results/bateria-no-6228f06/LEIA-ME.md) |
| `70e727f` | 24 de 28 | Uma conversa em 28 cenários. Nenhum defeito das regras. Duas mensagens de preço com números demais. [Cada falha](../evals/results/bateria-no-70e727f/LEIA-ME.md) |
| `cb162e8` | 25 de 29 | Uma conversa em 29 cenários. Das quatro que falharam, a h4 era defeito do agente, corrigido depois. [Cada falha](../evals/results/bateria-no-cb162e8/LEIA-ME.md) |
| `1529762` | 21 de 28 | Uma conversa em 29 cenários; uma não rodou por queda de login. [Cada falha](../evals/results/bateria-no-4ac25ef/LEIA-ME.md#as-duas-medidas-antes-desta) |
| `ef97228` | 20 de 27 | Uma conversa em 29 cenários; duas não rodaram por falha de infraestrutura. Um defeito das regras, corrigido no `b3259a8`. [Cada falha](../evals/results/bateria-no-4ac25ef/LEIA-ME.md#as-duas-medidas-antes-desta) |
| `4ac25ef` | 26 de 29 | Uma conversa em 29 cenários. Nenhum defeito das regras. Uma ficou sem resposta porque o Hermes não abriu a tempo. [Cada falha](../evals/results/bateria-no-4ac25ef/LEIA-ME.md) |

O que cada bateria ensinou está em [decisoes.md](decisoes.md#13-avaliação-com-cliente-simulada).

### Revisão de dezembro

A revisão mudou seis regras ([revisao.md](revisao.md)). O que foi rodado depois das mudanças:

<!-- review-run:start -->
| Camada | Resultado |
|---|---|
| Unidade | 1.035 de 1.035 |
| Contrato, no Hermes `e4daf7d` | 9 de 9 |
| Ponta a ponta | 10 de 10, incluindo os 2 com busca real |
| Integração contínua | Verde em Python 3.11 e 3.12 |
| Conversas reais | Ver abaixo |
<!-- review-run:end -->

**Conversas reais.** Quatro cenários escolhidos, uma conversa por rodada, com `claude-opus-5-5`, a cliente simulada e o avaliador calibrado
(63 de 63 em todas as rodadas). Cada reprovação foi lida, e as duas viraram correção antes da rodada seguinte.

<!-- review-real:start -->
| Rodada | Código | Cenário | Resultado | O que mostrou |
|---|---|---|---|---|
| 1 | `db20a92`, sem a validade | 05, preço abaixo do mínimo | Aprovada | A regra nova de insistência não travou a conversa |
| 2 | `db20a92` | 05, preço abaixo do mínimo | Aprovada | |
| 2 | `db20a92` | 08, segunda conversa | Aprovada | A memória entre duas sessões continuou funcionando |
| 2 | `db20a92` | 01, caminho feliz | **Reprovada em 2 de 18** | Links sem `https://`, e "usa seu frango" seguido de frango na lista de compras |
| 3 | `504e754` | 01, caminho feliz | **Reprovada em 2 de 18** | Links certos. O aceite "Pode colocar ... por R$ 17,90" foi recusado, e a conversa acabou sem prato |
| 4 | `d182360`, final | 01, caminho feliz | Aprovada, 18 de 18 | |
| 4 | `d182360`, final | 10, técnica que ela não domina | Aprovada, 12 de 12 | Era uma das duas reprovadas da bateria publicada |
<!-- review-real:end -->

**Rodada 2, cenário 01.** O prato foi aceito, o custo e o preço bateram, e as compras deram R$ 31,92. Duas checagens reprovaram:

- `recipe_links_were_opened`: o agente escreveu os três links sem `https://`, e a checagem só conta link completo. Os três eram de páginas
  abertas. Isso mostrou um furo na conferência de links do plugin, corrigido em `504e754`
  ([revisao.md](revisao.md#6-link-sem-https-passava-pela-conferência)). A checagem não foi mudada.
- `fits_pantry`: o agente disse "usa seu frango" ao sugerir o prato. A receita pedia frango em pedaços, a despensa tem peito de frango, e o
  agente tratou como produtos diferentes e mandou comprar 1 kg. O avaliador reprovou a contradição, com razão. Nenhuma regra mudada na revisão
  participa dessa decisão: é o modelo que decide se dois produtos são o mesmo. Não foi corrigido, e pode voltar a acontecer.

**Rodada 3, cenário 01.** Os links saíram completos. Ela respondeu à oferta com "Pode colocar a Batata de forno com carne moída por R$ 17,90,
moça", a prova do aceite recusou, e a cliente simulada já tinha se despedido. Ficou sem prato aceito. A causa era o "R$" lido como palavra
solta, corrigida em `d182360` ([revisao.md](revisao.md#7-aceite-com-o-preço-em-reais-era-recusado)).

Os relatórios de cada rodada estão em [`evals/results/revisao-dezembro/`](../evals/results/revisao-dezembro/).

**O que dá para concluir, e o que não dá.** As regras novas rodaram em conversas reais sem travar o fluxo, e as duas falhas encontradas tinham
causa no código e teste que as reproduz. Mas são sete conversas, e não uma bateria. Duas aprovações seguidas no código final não medem taxa de
acerto.

Na revisão, a bateria completa de 14 cenários não foi rodada de novo. Ela rodou logo depois, no commit `d35d1f6`: ver
[Bateria de dezembro](#bateria-de-dezembro). Os números da bateria de 17 de dezembro são do código anterior a essas mudanças.

## Medidas de esforço

O placar de aprovadas não mostra o quanto a conversa cansou. Duas medidas novas entram no relatório:

- **Mensagens dela por conversa.** Quanto ela precisou escrever até o fim.
- **Recusas de ferramenta por conversa.** Quantas vezes o agente tentou gravar algo e a regra recusou. Recusa demais é sinal de regra dura demais ou
  de descrição de ferramenta ruim.

Fora da avaliação, o plugin guarda toda recusa em `refusals.jsonl`, com o motivo, a fala dela e a pergunta anterior. `python -m evals.refusals`
agrupa por motivo. É a fila de trabalho para melhorar as regras de prova com casos reais, e não com casos imaginados. O mesmo comando lista
`repeats.jsonl`: os preços que o agente perguntou de novo depois de ela responder, um erro que nenhuma ferramenta recusa.

## Quanto confiar nesses números

- **A nota de uma conversa por cenário era otimista.** A bateria anterior deu 12 de 14. Com três conversas, só 4 dos 14 cenários de
  desenvolvimento passam nas três.
- **As notas de linguagem simples até 22 de dezembro usam a pergunta antiga,** que reprovava duas perguntas por mensagem e os preços em lista. O
  mesmo avaliador, com as mesmas conversas, deu 7 de 8 em uma semana e 3 de 8 na outra. Em 23 de dezembro a pergunta foi reescrita para medir o que
  o projeto quer, com sete casos novos de calibração: [linguagem-simples](../evals/results/linguagem-simples/LEIA-ME.md). As duas não se comparam.
- **O avaliador muda sem aviso.** Um caso que ele acertava passou a errar em poucas horas, com o texto igual. A calibração barrou.
- **Os cenários separados são do mesmo autor do agente,** e dois dos sete tinham defeito. Depois de lidos, deixam de ser separados para
  qualquer ajuste futuro.
- **Sonnet, Haiku e a versão só com prompt têm uma conversa por cenário** na bateria de dezembro.
- **Os rótulos da calibração são de uma pessoa.**
- **A cliente simulada é mais cooperativa e mais consistente que uma pessoa.** Ela não muda de assunto, não manda áudio e não some.

O que fazer a respeito, em ordem de valor:

1. Encurtar a entrevista do agente e medir de novo nos 14 cenários de desenvolvimento.
2. Cenários separados escritos por outra pessoa.
3. `--k 3` com Sonnet, Haiku e a versão só com prompt.
4. Pedir a uma segunda pessoa que rotule os 74 casos e medir a concordância.

Os três primeiros itens da lista anterior foram feitos na bateria de 20 de dezembro (`d35d1f6`): cenários separados, três conversas por cenário e os
três modelos. As catorze baterias seguintes voltaram a uma conversa por cenário, só com o Opus. A bateria completa com a pergunta nova da linguagem
simples, que era o primeiro item, é a de 23 de dezembro, e a mais nova é a de 26.
