# Sabor da Maria: consultora de cardápio e preço

Agente de IA que acompanha a Dona Maria da despensa até o preço no delivery. Ele é um perfil do
[Hermes Agent](https://github.com/nousresearch/hermes-agent), feito para o [desafio técnico](docs/desafio.md).

A conversa é do modelo. As regras são do código:

- **Nenhum prato é aceito** enquanto houver dúvida sobre equipamento, técnica, gás, energia, geladeira, tempo, ingredientes ou orçamento. Quem
  recusa é a ferramenta, então pressa ou insistência não furam a regra.
- **Nenhum valor em reais sai da cabeça do modelo.** Custo, orçamento, preço mínimo e lucro são calculados em Python a partir da planilha.
- **Ninguém responde por ela.** Confirmar a cozinha, aceitar um prato e escolher o preço exigem palavras que ela escreveu na conversa.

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
| 2.1 Receitas reais da internet | `web_search` e `web_extract`. `recipe_register` só aceita página que foi aberta e compara cada linha com o texto dela |
| 2.2 Descobrir o que impede o prato | `dish_check` lista cada pendência com a pergunta a fazer. Um catálogo lê o modo de preparo, para "asse por 20 minutos" virar "precisa de forno" |
| 2.3 O que tem, o que falta, quanto custa | `dish_check` e `purchase_quote`. Compra é por embalagem, e a sobra serve ao próximo prato |
| 2.4 CMV, taxa de 10% e preço | `price_scenarios` e `price_choose`. Mostra a conta, o preço mínimo e três opções. Ela escolhe |

## Decisões de arquitetura

Resumo. As alternativas, as evidências e o que me faria mudar de ideia estão em [docs/decisoes.md](docs/decisoes.md).

| Tema | Escolha | Por quê |
|---|---|---|
| Extensão | Um plugin do Hermes, não um servidor MCP | Só o plugin vê as mensagens dela e as páginas abertas, e sem isso não dá para conferir uma confirmação |
| Modelo | `claude-opus-5-5`, esforço médio | Conversa longa, muitas ferramentas e português natural. Os modelos menores são medidos nos mesmos cenários |
| Contexto | `SOUL.md` curto, e o estado vivo a cada mensagem | Regra fixa fica no prompt. Saldo e pendência mudam, então chegam frescos e não dependem da memória do modelo |
| Memória | Quatro camadas, cada uma com um dono | Fato que custa dinheiro fica em arquivo conferido. Gosto e jeito dela ficam na memória do Hermes |
| Skills | Quatro procedimentos curtos | Entram só na hora certa: conduzir, pesquisar, entrevistar, precificar |
| Ferramentas | Lista fechada | Sem terminal, arquivos, navegador ou mensagens. Uma página maliciosa não tem o que acionar |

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
| Comprar e não conseguir fazer | `dish_decide` recusa com qualquer pendência. A lista de compras só existe para prato aceito |
| O modelo dizer "sim" por ela | Confirmação exige uma frase literal. "Sim" curto só vale na última mensagem |
| Receita ou link inventado | A página precisa ter sido aberta. Ingrediente que não está nela volta marcado para conferir |
| Conta errada na resposta | Todo valor em reais é comparado com o que as ferramentas, as páginas e ela disseram |
| Ordem escondida em página ou receita colada | Páginas nunca contam como fala dela, e não há ferramenta perigosa para acionar |
| Planilha ambígua | "1 un" sem tamanho vira pergunta, não suposição |

## Testes e avaliações

| Camada | O que prova | Comando |
|---|---|---|
| Unidade | Regras, contas e leitura da planilha | `pytest` |
| Contrato | O plugin carrega no Hermes real, e só as ferramentas permitidas ficam ativas | `scripts/contract.sh` |
| Ponta a ponta | Duas conversas no Hermes real, com um modelo de mentira que segue um roteiro | `python -m pytest tests/e2e` |
| Conversas reais | O comportamento com um modelo de verdade | `python -m evals.run --k 3 --max-usd 10` |

Só a última camada precisa de chave e gasta dinheiro. O comando para quando chega ao limite informado. Para preparar o ambiente:
`pip install pytest -r evals/requirements.txt`, com Python 3.11 ou mais novo.

Nas conversas reais, outro modelo faz o papel da Dona Maria e **só conta um obstáculo se for perguntado**. São
[nove cenários](evals/scenarios/), entre eles forno quebrado, pressa no mercado, orçamento estourado e receita com ordens escondidas. Código
corrige o que tem resposta certa, e um modelo avaliador responde perguntas de sim ou não sobre clareza e tom. A mesma bateria roda numa
[versão só com prompt](evals/baseline/), para medir o que o plugin acrescenta.

<!-- results:start -->
### Resultados

As conversas com modelo real **ainda não foram rodadas**. Unidade, contrato e ponta a ponta passam.
<!-- results:end -->

## Limites conhecidos

- **O lucro mostrado é sobre os ingredientes.** Gás, energia, embalagem e trabalho ficam de fora, como no desafio, e o agente avisa.
- **A frase dela prova que ela falou, não que o modelo entendeu certo.** Uma leitura errada ainda é possível.
- **Medidas caseiras viram gramas por uma tabela média.** Uma xícara de farinha varia de cozinha para cozinha. O valor aparece como estimado.
- **O catálogo de equipamentos é uma lista de palavras.** Um utensílio raro depende de o modelo declarar.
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
docs/                                     desafio, decisões e roteiro da demonstração
```
