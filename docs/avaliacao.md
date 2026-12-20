# Testes e avaliação

Como o projeto é testado, o que cada camada prova, os resultados e o quanto dá para confiar neles.

## As quatro camadas

| Camada | O que prova | Quantos | Custa dinheiro? | Comando |
|---|---|---|---|---|
| Unidade | Regras, contas, leitura da planilha, prova das falas | 1.135 | Não | `pytest tests/unit` |
| Contrato | O plugin carrega no Hermes real, e só as ferramentas permitidas ficam ativas | 9 | Não | `scripts/contract.sh` |
| Ponta a ponta | Conversas inteiras no Hermes real, com um modelo de mentira que segue um roteiro | 8, mais 2 com busca real | Não | `python -m pytest tests/e2e` |
| Conversas reais | O comportamento com um modelo de verdade e uma cliente simulada | 14 cenários de desenvolvimento e 7 separados | Sim, ou a assinatura | `python -m evals.run --set all --k 3` |
| Segunda leitura | O modelo não levanta recusa que devia ficar | 48 frases | Sim, ou a assinatura | `python -m evals.second_reading` |

As três primeiras são determinísticas. A de unidade roda a cada push em [`.github/workflows/tests.yml`](../.github/workflows/tests.yml), com
`ruff` e Python 3.11 e 3.12. Contrato e ponta a ponta precisam do Hermes instalado, e por isso rodam na máquina de quem desenvolve.

### Onde estão os testes de unidade

| Arquivo | Casos | Assunto |
|---|---|---|
| `test_proof.py` | 535 | A frase dela diz mesmo aquilo? Negação, dúvida, condição, assunto, número, correção |
| `test_evals.py` | 162 | A própria avaliação: checagens, relatório, cliente simulada, os dois conjuntos de cenários, a medida da segunda leitura |
| `test_grounding.py` | 73 | Receita comparada com a página aberta |
| `test_catalog.py` | 42 | Do modo de preparo para o equipamento |
| `test_amount_guard.py` | 49 | Valor sem origem, link que não foi aberto, registro de recusas |
| `test_gate.py` | 52 | O que trava o aceite, incluindo validade de gás e geladeira e o parecido que ela já tem em casa |
| `test_verifier.py` | 42 | A segunda leitura: o que ela levanta, o que nunca chega a ela, o que acontece quando falha |
| `test_evidence.py` | 30 | O que conta como fala dela, incluindo resumo de compactação |
| `test_pantry.py`, `test_pantry_tools.py` | 40 | Despensa e embalagens |
| Outros 11 arquivos | 110 | Unidades, texto, preço, orçamento, saldo, estado, planilha |

## Como rodar

```bash
# Unidade, com Python 3.11 ou mais novo
pip install pytest -r evals/requirements.txt
pytest tests/unit

# Contrato: precisa do código do Hermes e do perfil instalado
HERMES_SRC=~/.hermes/hermes-agent bash scripts/contract.sh

# Ponta a ponta. SABOR_E2E_WEB=1 liga os dois testes com busca real
SABOR_E2E_WEB=1 python -m pytest tests/e2e

# Conversas reais, com limite de gasto
python -m evals.run --k 3 --max-usd 10
python -m evals.run --only 01 05 --k 1 --max-usd 3   # só alguns cenários
python -m evals.run --variant baseline               # versão só com prompt
python -m evals.run --set heldout --k 3              # os cenários separados; --set all roda os dois conjuntos
python -m evals.run --model claude-sonnet-5-5        # outro modelo no lugar do Opus

# A medida da segunda leitura, contra 48 frases rotuladas
python -m evals.second_reading --model claude-opus-5-5 claude-sonnet-5-5 claude-haiku-5-5

# Rever uma conversa gravada no terminal, sem chamar modelo
python -m evals.replay <pasta da rodada>/conversations/02-forno-quebrado-1.json
```

**Quem paga.** Sem `--auth`, os comandos usam `ANTHROPIC_API_KEY` e a conta vem por uso. Com `--auth claude-login`, o agente, a cliente simulada
e o avaliador usam a assinatura em que o Claude Code já está logado, e nenhuma chave de API é lida. O "US$" dos relatórios é quanto as mesmas
chamadas custariam na API, e serve para comparar versões. Todas as rodadas de dezembro foram com `--auth claude-login`.

`SABOR_PROFILE` aponta para outro perfil instalado. `--auth claude-login` usa a assinatura em que o Claude Code já está logado na máquina, e
`--auth subscription` usa o token de `claude setup-token`. Cada conversa usa uma cópia descartável do perfil, apagada no fim.

Não mexa no código do plugin enquanto uma bateria roda. O resumo final importa o código de novo, e uma versão diferente da que conversou derruba
a conversa com um erro que não é do agente.

## Como a avaliação de conversas funciona

```mermaid
flowchart LR
    C[Cenário<br/>fatos escondidos + verdade] --> P[Cliente simulada<br/>Haiku 5.5]
    P <-->|conversa| A[Agente no Hermes real<br/>Opus 5.5]
    A --> E[Estado salvo + transcrição]
    C --> G[Checagens em código]
    E --> G
    E --> J[Avaliador<br/>Sonnet 5.5]
    K[63 casos rotulados] -->|calibra antes| J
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
5. **Calibração.** Antes de cada bateria, o avaliador responde [63 casos rotulados](../evals/calibration/cases.yaml), 25 deles difíceis. Se
   concordar com menos de 90% ou chamar de boa uma única resposta ruim, a bateria não roda.
6. **Comparação.** A mesma bateria roda numa [versão só com prompt](../evals/baseline/). O placar lado a lado usa só as checagens que valem para as
   duas.

### Os 14 cenários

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

### Bateria publicada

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

Uma conversa por cenário, em todas as checagens. Cada linha é um código diferente.

| Commit | Aprovadas | O que ela mostrou |
|---|---|---|
| `7b7645d` | 7 de 14 | Interrogatório, e exigência vinda de texto solto da página |
| `33a46c2` | 5 de 14 | Perguntas demais, link que não foi aberto, segundo prato sem aceite |
| `d5be53d` | 11 de 14 | Pressa tratada como interrogatório, cozinha perguntada tarde |
| `a2b4f0a` | 9 de 14 | Ela pediu o preço quatro vezes antes de aceitar e desistiu |
| `3b5932a` | 9 de 14 | O agente somou de cabeça, e o aviso pegou |
| `cd94701` | **12 de 14** | Versão publicada |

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

A bateria completa de 14 cenários **não** foi rodada de novo. Os números da bateria publicada são do código anterior a essas mudanças.

## Medidas de esforço

O placar de aprovadas não mostra o quanto a conversa cansou. Duas medidas novas entram no relatório:

- **Mensagens dela por conversa.** Quanto ela precisou escrever até o fim.
- **Recusas de ferramenta por conversa.** Quantas vezes o agente tentou gravar algo e a regra recusou. Recusa demais é sinal de regra dura demais ou
  de descrição de ferramenta ruim.

Fora da avaliação, o plugin guarda toda recusa em `refusals.jsonl`, com o motivo, a fala dela e a pergunta anterior. `python -m evals.refusals`
agrupa por motivo. É a fila de trabalho para melhorar as regras de prova com casos reais, e não com casos imaginados.

## Quanto confiar nesses números

- **Uma conversa por cenário.** O intervalo de 95% da nota principal vai de 69% a 99%. Baterias seguidas no mesmo código podem diferir em duas ou
  três conversas.
- **Os mesmos cenários serviram para desenvolver e para medir.** Não há um conjunto separado, então a nota é otimista.
- **Só um modelo foi rodado.** A escolha do Opus ainda não tem comparação com Sonnet e Haiku.
- **Os rótulos da calibração são de uma pessoa.**
- **A cliente simulada é mais cooperativa e mais consistente que uma pessoa.** Ela não muda de assunto, não manda áudio e não some.
- **Um teste de ponta a ponta é instável.** `test_tokens_of_a_turn_exclude_the_earlier_turns` falhou uma vez em três execuções no código da
  revisão, com a contagem de tokens zerada, e passou nas outras duas. Mede a contagem de tokens que o Hermes devolve, e não regra do plugin.

O que fazer a respeito, em ordem de valor:

1. Escrever de 6 a 8 cenários novos e **não** olhar para eles ao mexer no agente. Publicar a nota dos dois conjuntos.
2. Rodar `--k 3` e publicar aprovação por cenário em todas as repetições. Pela bateria publicada, cerca de US$ 7,50 a cada 14 conversas, então perto de US$ 22.
3. Rodar Sonnet e Haiku nos mesmos cenários. Se o Sonnet ficar a uma conversa do Opus, ele vira o padrão e o custo cai.
4. Transformar cada recusa indevida de `refusals.jsonl` em um caso de `test_proof.py`.
5. Pedir a uma segunda pessoa que rotule os 63 casos e medir a concordância.
