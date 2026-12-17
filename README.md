# Sabor da Maria: consultora de cardápio e preço

Agente de IA que acompanha a Dona Maria da despensa até o preço no delivery. Ele é um perfil do
[Hermes Agent](https://github.com/nousresearch/hermes-agent), feito para o [desafio técnico](docs/desafio.md).

A conversa é do modelo. As regras são do código:

- **Nenhum prato é aceito** enquanto houver dúvida sobre equipamento, técnica, gás, energia, geladeira, tempo, ingredientes ou orçamento. Quem
  recusa é a ferramenta, então pressa ou insistência não furam a regra.
- **A conta não é do modelo.** Custo, orçamento, preço mínimo e lucro são calculados em Python a partir da planilha. Se ele escrever um valor em
  reais que não veio dali, de uma página ou dela, a resposta sai com um aviso.
- **Ninguém responde por ela.** Confirmar a cozinha, aceitar um prato e escolher o preço exigem palavras que ela escreveu, e as palavras têm de
  falar daquilo. "Acho que sim" não confirma, e "não tenho forno" não vira "tem forno".

## Instalar e usar

Você precisa do Hermes Agent e de uma chave da API da Anthropic.

```bash
# 1. Hermes Agent, se ainda não tiver
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash

# 2. Este perfil, separado de qualquer outro uso do Hermes na máquina
git clone https://github.com/carloslibardo/sabor-da-maria-agent
hermes profile install ./sabor-da-maria-agent --name sabor --alias

# 3. A chave, em ~/.hermes/profiles/sabor/.env
cp ~/.hermes/profiles/sabor/.env.EXAMPLE ~/.hermes/profiles/sabor/.env

# 4. Conversar
sabor chat
```

Para teste pessoal, dá para usar a sua assinatura do Claude no lugar da chave. O caminho é o plugin que os autores do Hermes publicam, que conversa
com o Claude Code oficial: `hermes -p sabor plugins install claude-subscription-directsdk`, o token de `claude setup-token` em
`CLAUDE_CODE_OAUTH_TOKEN` no `.env`, e `provider: claude-subscription-directsdk-experimental` no `config.yaml` do perfil.

A busca na internet funciona sem outra chave. Para usar outra planilha, aponte `SABOR_DESPENSA` para ela no mesmo `.env`. Na conversa,
`/cardapio` mostra pratos, compras e preços sem chamar o modelo.

Testado no Hermes `e4daf7d` (v1.0.4).

## Como funciona

```text
Dona Maria
    │  mensagem
    ▼
Hermes ── SOUL.md (quem é) + skills (como conduzir) + memória (gosto dela)
    │
    │  antes de cada resposta, o plugin entrega o estado atual:
    │  orçamento livre, pratos, o que se sabe da cozinha
    ▼
Modelo ──► web_search / web_extract ──► receitas reais
    │
    └────► 11 ferramentas do plugin ──► despensa, cozinha, pratos, compras, preço
                     │
                     ├─ confere a frase dela, a página aberta e as pendências
                     └─ grava em state.json, com histórico em events.jsonl
    │
    ▼
Resposta ── valor em reais sem origem conhecida sai com um aviso
```

| O desafio pede | Onde está |
|---|---|
| 2.1 Receitas reais da internet | `web_search` e `web_extract`. `recipe_register` só aceita página que foi aberta e compara ingredientes, quantidades e rendimento com o texto dela. Diferença trava o prato até corrigir ou ela concordar |
| 2.2 Descobrir o que impede o prato | `dish_check` lista cada pendência com a pergunta a fazer. Um catálogo lê o modo de preparo, para "asse por 20 minutos" virar "precisa de forno" |
| 2.3 O que tem, o que falta, quanto custa | `dish_check` e `purchase_quote`. Compra é por embalagem, e a sobra serve ao próximo prato. O nome do que falta só aparece depois que a cozinha está confirmada |
| 2.4 CMV, taxa de 10% e preço | `price_scenarios` e `price_choose`. Mostra a conta, o preço mínimo e três opções, simula o preço que ela quiser, e ela escolhe |

## Decisões de arquitetura

Resumo. As alternativas, as evidências e o que me faria mudar de ideia estão em [docs/decisoes.md](docs/decisoes.md).

| Tema | Escolha | Por quê |
|---|---|---|
| Extensão | Um plugin do Hermes, não um servidor MCP | Só o plugin vê as mensagens dela e as páginas abertas, e sem isso não dá para conferir uma confirmação |
| Modelo | `claude-opus-5-5`, esforço médio | Conversa longa, muitas ferramentas e português natural. Os modelos menores são medidos nos mesmos cenários |
| Contexto | `SOUL.md` curto, e o estado vivo a cada mensagem | Regra fixa fica no prompt. Saldo e pendência mudam, então chegam frescos e não dependem da memória do modelo |
| Memória | Quatro camadas, cada uma com um dono | Fato que custa dinheiro fica em arquivo conferido. Gosto e jeito dela ficam na memória do Hermes |
| Skills | Quatro procedimentos curtos | Entram só na hora certa: conduzir, pesquisar, entrevistar, precificar |
| Ferramentas | Lista fechada, em todos os canais do Hermes | Sem terminal, arquivos, navegador ou mensagens. Uma página maliciosa não tem o que acionar |

### Memória e aprendizado

1. **Estado do plugin**: cozinha, pratos, compras, preços e rendimento real, sempre com a frase dela como prova.
2. **Memória do Hermes**: gosto, jeito de falar e preferências.
3. **Busca em conversas antigas**: o que foi dito em outro dia.
4. **Skills**: o modo de conduzir. O agente pode propor mudanças, e uma pessoa aprova com `/skills pending`.

O aprendizado que mexe com dinheiro é explícito. Se ela conta que a receita rendeu 5 porções e não 6, `dish_feedback` refaz o custo e o preço
mínimo e avisa quando o preço escolhido deixou de compensar.

### Proteções

| Risco | Proteção |
|---|---|
| Comprar e não conseguir fazer | `dish_decide` recusa com qualquer pendência. Antes disso, a ferramenta diz quantos itens faltam, e não quais |
| O modelo dizer "sim" por ela | A confirmação leva uma frase dela, sem negação e sem dúvida, que fala daquele assunto. Um "sim" curto só responde à última pergunta, e a no máximo dois fatos |
| Receita ou link inventado | A página precisa ter sido aberta. Linha, quantidade ou rendimento diferente da página trava o aceite, menos quantidade marcada como estimada. Unidade, quantidade ou rendimento que a página não diz também trava, até ela responder |
| Conta errada na resposta | Todo valor em reais da resposta é comparado com o que as ferramentas, as páginas e ela disseram. O que não bate sai com aviso |
| Preço de compra trocado por um pior | Estimativa não substitui preço da internet, e nenhum dos dois substitui o que ela contou |
| Ordem escondida em página ou receita colada | Páginas nunca contam como fala dela, e não há ferramenta perigosa para acionar |
| Planilha ambígua | "1 un" sem tamanho vira pergunta, não suposição |

## Testes e avaliações

| Camada | O que prova | Comando |
|---|---|---|
| Unidade | Regras, contas e leitura da planilha | `pytest` |
| Contrato | O plugin carrega no Hermes real, e só as ferramentas permitidas ficam ativas | `scripts/contract.sh` |
| Ponta a ponta | Três conversas no Hermes real, com um modelo de mentira que segue um roteiro | `python -m pytest tests/e2e` |
| Conversas reais | O comportamento com um modelo de verdade | `python -m evals.run --k 3 --max-usd 10` |

Só a última camada gasta dinheiro. O comando para quando chega ao limite informado. Com `--auth claude-login` ela usa a assinatura em que o Claude Code já está
logado na máquina, e com `--auth subscription` o token de `claude setup-token`.
Para preparar o ambiente: `pip install pytest -r evals/requirements.txt`, com Python 3.11 ou mais novo. Contrato e ponta a ponta precisam também
do Hermes e do perfil `sabor` instalados. O contrato usa ainda o código do Hermes em `~/src/hermes-agent` (ou em `HERMES_SRC`) e o ambiente de
testes dele.

Nas conversas reais, outro modelo faz o papel da Dona Maria e **só conta um obstáculo se for perguntado**. São
[14 cenários](evals/scenarios/), entre eles forno quebrado, pressa no mercado, técnica que ela não domina, resposta na dúvida, ordem escondida em
uma página e forno que pifa depois do aceite.

Cada cenário diz **o que é verdade na cozinha dela e quanto o prato custa de fato**, em contas feitas à mão. A correção compara o agente com isso,
e não com o que ele mesmo anotou. Código corrige o que tem resposta certa. Um modelo avaliador responde perguntas de sim ou não, e antes de cada
bateria ele próprio é medido em [casos rotulados](evals/calibration/cases.yaml): se chamar de boa uma resposta ruim, a bateria não roda.

A mesma bateria pode rodar numa [versão só com prompt](evals/baseline/), para medir o que o plugin acrescenta. A comparação usa só as checagens que valem
para as duas.

<!-- results:start -->
### Resultados

Rodada final, no commit `cd94701`: 14 cenários, uma conversa cada, com `claude-opus-5-5`. A versão só com prompt rodou no mesmo commit.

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

**O que o plugin compra:** segurança. Sem ele, o agente deixou a Dona Maria começar uma produção diária com o gás acabando. **O que ele custa:** o dobro
do preço e uma entrevista mais longa.

**As duas reprovadas.** No cenário do camarão, ela diminuiu a receita, as compras deram R$ 68,95, e o agente aceitou. Ele acertou, mas a checagem reprova
qualquer camarão aceito, e não a mudei. No da técnica que ela não domina, a regra recusou um
"o forno funciona bem" claro, e o agente perguntou do forno de novo e pediu que ela repetisse a frase. Essa é uma fraqueza real.

**Cuidado com o número.** É uma conversa por cenário, e a nota varia entre rodadas: as anteriores, com versões diferentes do código, deram 7, 5, 11, 9 e
9 de 14. Os mesmos cenários serviram para desenvolver e para medir. Os outros modelos não foram rodados.
[Conversas com o plugin](evals/results/final-opus-5-5-cd94701/), [só com prompt](evals/results/so-prompt-opus-5-5-cd94701/) e
[o histórico](docs/decisoes.md#13-avaliação-com-cliente-simulada).

Passam também 994 testes de unidade, 9 de contrato e 10 de ponta a ponta, estes com busca real na internet.
<!-- results:end -->

## Limites conhecidos

- **O lucro mostrado é sobre os ingredientes.** Gás, energia, embalagem e trabalho ficam de fora, como no desafio, e o agente avisa.
- **A prova é por regras de linguagem.** Elas barram negação, dúvida, assunto trocado e fala antiga, mas português falado tem mais jeitos do que
  qualquer lista. Na dúvida, a ferramenta recusa e o agente pergunta de novo. Dois furos conhecidos: "tenho, faço bolo e queima" ainda vale como forno
  bom, e um "sim" a "quer ver os números antes?" ainda pode valer como aceite do prato.
- **A entrevista pode cansar.** Um prato com vários equipamentos gasta uma mensagem para cada um, porque "tenho só um" não diz qual.
- **O aviso de valor olha a resposta final.** Um recado que o modelo escreva no meio do trabalho, entre uma ferramenta e outra, não passa por ele.
- **Medidas caseiras viram gramas por uma tabela média.** Uma xícara de farinha varia de cozinha para cozinha. O valor aparece como estimado.
- **O catálogo de equipamentos é uma lista de palavras.** Um utensílio raro depende de o modelo declarar.
- **O nome do ingrediente não é conferido com a linha da receita.** Linha e quantidade são, mas o modelo poderia chamar de frango a linha da batata.
- **O perfil atende uma cozinha.** Duas pessoas no mesmo perfil dividem a mesma despensa.

## Onde está cada coisa

```text
SOUL.md, config.yaml, distribution.yaml   perfil do Hermes
skills/                                   quatro procedimentos
plugins/sabor-da-maria/                   plugin: ligação com o Hermes
plugins/sabor-da-maria/sabor/             regras, sem depender do Hermes
data/                                     planilha da Dona Maria
evals/                                    cenários, avaliador, versão só com prompt e resultados
tests/                                    unidade, contrato e ponta a ponta
specs/001-consultora-cardapio/            especificação, plano e tarefas, feitos com GitHub Spec Kit
.specify/, .claude/skills/                arquivos que o Spec Kit instala: modelos, scripts e comandos
docs/                                     desafio, decisões e roteiro da demonstração
```
