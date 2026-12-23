# Memória e aprendizado

O que o agente lembra, onde cada coisa fica guardada, o que ele aprende sozinho e o que espera uma pessoa aprovar.

## A regra que separa as camadas

> Se um erro nessa informação custa dinheiro, ela fica em arquivo conferido. Se custa só uma sugestão ruim, fica na memória livre.

"Restam R$ 23,40" e "o forno não funciona" decidem compras. "Gosta de cozinhar frango" decide só a próxima sugestão.

## As quatro camadas

| Camada | Onde fica | O que guarda | Quem escreve | Conferência |
|---|---|---|---|---|
| 1. Estado do plugin | `state.json` | Cozinha, pratos, compras, preços, rendimento real | As ferramentas | Cada fato leva a frase dela. Tudo o que muda vai para `events.jsonl` |
| 2. Memória do Hermes | `memories/` | Gosto, jeito de falar, preferências | O modelo | Nenhuma. Nenhuma ferramenta lê preço, cozinha ou prato dali |
| 3. Conversas antigas | Banco de sessões do Hermes | O que foi dito em outro dia | O Hermes | Busca sob demanda, com `session_search` |
| 4. Skills | `skills/` | O modo de conduzir | Uma pessoa. O agente só propõe | `/skills pending` |

### Por que a memória do Hermes não basta

Ela tem dois blocos de texto livre, de 2.200 e 1.375 caracteres, congelados no início da sessão. Serve para preferências. Não serve para saldo: um
número guardado ali fica velho no primeiro aceite, e nada confere se ele está certo.

### Por que não um banco vetorial ou um provedor de memória

São 37 ingredientes, uma cozinha e meia dúzia de pratos. Não existe problema de busca para resolver. Um provedor externo traria outra conta, outra
chave e um segundo lugar para os mesmos fatos. O que mudaria essa conta está em [alternativas.md](alternativas.md#7-memória-externa-ou-banco-vetorial).

## O estado não guarda saldo

`state.json` guarda os fatos: o que ela disse da cozinha, as receitas, os preços de compra, os aceites. Estoque e orçamento **não** são guardados.
A cada leitura, o plugin parte da planilha e reaplica os pratos aceitos, em ordem. Desistir de um prato que ainda não foi feito, corrigir um preço ou
informar outro rendimento só muda o fato, e a conta é refeita na leitura seguinte. Não existe contador para desandar.

O que já aconteceu fica anotado como fato. Prato cozinhado que sai do cardápio continua gasto, com o preço que ela pagou na época. Compra feita é um
fato próprio, fora do prato: ele pode sair do cardápio, e o dinheiro continua gasto. Quando não dá para saber se ela comprou, a compra fica em dúvida
no estado, e o agente pergunta até ela dizer sim ou não. O porquê está na [decisão 25](decisoes.md#25-dinheiro-gasto-não-depende-do-prato).

## O que tem validade

Nem todo "sim" vale para sempre.

| Fato | Vale até | Motivo |
|---|---|---|
| Forno, panela de pressão, técnica, bocas, tempo, energia | Ela dizer outra coisa | São da casa e dela |
| Gás e espaço na geladeira | O cardápio crescer, ou passar uma semana | O que bastava para um prato pode não bastar para dois. E o gás acaba |
| Contorno combinado para gás ou geladeira | 7 dias | Cozinhar tudo de uma vez resolve esta semana, e não a próxima |
| Aceite e preço | Ela desistir ou trocar | Só valem com a última mensagem dela |
| Página aberta | As 40 mais recentes | É o que cabe conferir |

A validade de uma semana entrou na revisão de dezembro. Antes dela, um "o gás dá conta" de três meses atrás liberava um prato novo.

## O que entra em cada conversa

O modelo nunca trabalha de memória. Antes de cada resposta, o plugin anexa à mensagem dela o estado atual:

```text
<estado_sabor_da_maria>
Orçamento de compras: R$ 80,00; comprometido R$ 4,50; livre R$ 75,50
Aceitos: Escondidinho de frango (preço R$ 10,90)
Cozinha: bocas do fogão: sim (4); gás: sim; forno: não
Recusados: Feijoada (dá muito trabalho)
Aprendizados: Escondidinho de frango: rendeu 5 porções; Escondidinho de frango: levou 100 minutos
Em conversa: Torta de frango [id torta-de-frango] (falta: Sem forno, quer adaptar a receita ou prefere outro prato?)
</estado_sabor_da_maria>
```

O bloco tem no máximo 2.500 caracteres. Os pratos em conversa vêm por último, porque são o que pode ser cortado: `menu_summary` traz a lista
inteira. A cozinha, os recusados e os aprendizados só seriam cortados depois deles.

Por isso a segunda conversa começa de onde a primeira parou, sem perguntar de novo. O cenário `08-segunda-conversa` mede exatamente isso.

## O ciclo de aprendizado

São três ciclos, do mais rápido ao mais lento. Quanto mais longe do dinheiro, mais automático.

```mermaid
flowchart LR
    A[Ela cozinha e conta como foi] -->|dish_feedback| B[Custo e preço mínimo refeitos]
    B -->|alerta| C[Preço escolhido deixou de compensar?]
    D[Ferramenta recusa] -->|refusals.jsonl| E[Pessoa lê e separa a recusa errada]
    E --> F[Vira caso de teste] --> G[A regra muda]
    H[Agente propõe mudar uma skill] -->|/skills pending| I[Pessoa aprova ou recusa]
```

### 1. Com ela, sem aprovação: fatos conferidos

- **Rendimento e tempo reais.** Ela conta que a receita rendeu 5 porções e não 6. `dish_feedback` refaz o custo por porção e o preço mínimo, e
  avisa se o preço escolhido ficou abaixo do mínimo. O número precisa estar na frase dela.
- **Estoque contado.** Ela conta quanto sobrou. `pantry_update` corrige a despensa, sem descontar de novo o prato que já foi feito. A compra de um
  prato aceito continua na conta, a não ser que ela diga que não comprou.
- **Compra feita.** "Comprei o creme" ou "não comprei" vai para `purchase_done`. Se ela contar quanto pagou, vale o valor pago, e não o planejado.
- **Preço de compra.** O preço que ela paga substitui o da internet, que substitui a estimativa. Nunca o contrário.
- **Cozinha.** Se o forno pifa depois do aceite, o fato muda e o prato aceito gera um alerta em toda mensagem, até resolver.
- **Jeito de atender.** "Fala mais curto" ou "você pergunta demais" vai para `agent_feedback`, com as palavras dela, e chega em toda conversa
  seguinte. Só muda como o agente fala: nenhuma regra, conta ou aceite lê esses pedidos. Ficam os 5 mais novos.

Esse ciclo é automático porque cada informação passa pela mesma prova das outras.

### 2. Com quem mantém o agente: recusas

Toda vez que uma ferramenta recusa, o plugin anota em `refusals.jsonl` o motivo, a última mensagem dela e a pergunta que ela respondia.
Quando a segunda leitura entra, o veredito vai para `verifier.jsonl`, com a frase dela, a recusa e o motivo. Uma recusa levantada pela segunda leitura
só aparece ali, e o comando abaixo não lê esse arquivo.

```bash
python -m evals.refusals        # agrupa as recusas por motivo, com as frases
```

Uma recusa pode estar certa ("acho que sim" não confirma) ou errada ("o forno funciona bem. Mas espinafre eu não faço" foi recusada por causa do
"mas"). Só uma pessoa sabe dizer. A recusa errada vira um caso em `tests/unit/test_proof.py`, e só então a regra muda. É o mesmo caminho que as
quinze revisões da prova seguiram à mão, agora com os dados gravados em vez de garimpados.

Há um erro que nenhuma ferramenta recusa: perguntar de novo um preço que ela já deu. O plugin compara cada resposta com os preços guardados e anota o caso
em `repeats.jsonl`, com a fala dela e a resposta inteira. A resposta não muda. O mesmo comando mostra essa lista, e o caminho é igual: uma pessoa lê, o
caso vira teste ou cenário, e só então algo muda. O cenário 17 nasceu assim.

O que as pessoas dizem do agente vai para `feedback.jsonl`, sempre com a resposta que veio antes. São três origens:

- **`/feedback` e o texto.** Para quem usa ou testa. O plugin guarda as palavras inteiras, sem passar pelo modelo, e o agente já as recebe na mensagem
  seguinte. `/feedback` sozinho mostra os guardados, e `/feedback apagar f1` tira um. O registro guarda a resposta que a pessoa acabou de ler.
- **Na conversa.** O que o agente guardou com `agent_feedback`.
- **Reclamação percebida.** "Já te falei", "você não anotou", "não entendi": o plugin nota por palavras, anota, e avisa o modelo para olhar o estado
  antes de perguntar de novo. Nada é guardado como pedido dela só por isso.

`python -m evals.refusals` mostra também essa lista. O caminho é o mesmo: uma pessoa lê, o caso vira teste ou cenário, e só então a regra muda.

O relatório das avaliações mostra a mesma medida por conversa: quantas mensagens ela precisou mandar e quantas recusas aconteceram.

### 3. Com aprovação: o modo de conduzir

O agente pode propor mudanças nas próprias skills. Elas não entram sozinhas: `skills.write_approval: true` deixa cada proposta em uma fila, e uma
pessoa aprova com `/skills pending`.

O motivo: uma skill alterada muda todas as conversas seguintes, e este agente lê páginas da internet. Um agente que lê texto de terceiros não
deve reescrever o próprio procedimento sem que alguém veja.

Na primeira conversa com um modelo real, o agente propôs duas mudanças. Uma virou texto de skill. A outra descrevia um defeito do código, e foi
corrigida no código.

## O que o agente não aprende sozinho

- **As regras da prova.** Mudam só com teste novo.
- **O orçamento e a taxa.** São do desafio: R$ 80,00 e 10%.
- **Preço de concorrente e de mercado.** Só o que ela contar ou o que estiver em uma página aberta.

## Limites conhecidos

- **O que foi pouco medido.** `dish_feedback` tem teste de unidade e uma conversa real, a do cenário 15 na
  [bateria dos casos difíceis](../evals/results/casos-dificeis/LEIA-ME.md). Prato recusado com o motivo tem teste de unidade. O gosto que fica só na
  memória do Hermes ainda não tem teste nem checagem em conversa. O cenário 08 mede a cozinha e o preço lembrados.
- Uma skill aprovada muda só o perfil instalado. Leve o texto para `skills/` no repositório, ou o próximo `hermes profile update` apaga. Ninguém é
  avisado de uma proposta nova: olhe `/skills pending` de tempos em tempos.
- O gosto fica só na memória livre quando ela diz "não gosto de fritura" sem haver um prato registrado. A memória tem limite de tamanho, e o
  Hermes decide o que resumir.
- A memória livre do Hermes não pede aprovação, porque a pergunta cairia na própria Dona Maria. O agente só escreve ali durante a conversa: a
  revisão que o Hermes faria sozinho a cada 10 mensagens está desligada (`memory.nudge_interval: 0`), porque ela também lê páginas. Uma página maliciosa poderia induzir o agente a guardar uma frase ali. Ela não muda preço nem
  aceite, porque nenhuma ferramenta lê a memória, mas pode piorar uma sugestão.
- `refusals.jsonl` e `verifier.jsonl` guardam frases dela. Cada um fica na pasta do perfil, na máquina de quem roda, e perde a metade mais antiga ao
  passar de 1 MB.
- Não há promoção automática de recusa para teste. É de propósito: quem decide se uma recusa foi errada é uma pessoa.
