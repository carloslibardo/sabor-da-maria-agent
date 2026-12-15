# Decisões

Cada decisão traz o que foi escolhido, o que foi deixado de lado, a evidência e o que me faria mudar de ideia. As referências ao Hermes são do
commit `e4daf7d`.

## 1. Plugin, e não MCP, script ou só prompt

**Escolha.** Um plugin com 11 ferramentas e três ganchos (`pre_llm_call`, `post_tool_call`, `transform_llm_output`).

**Alternativas.** Um servidor MCP recebe só os argumentos que o modelo manda. Ele não vê a mensagem dela, então não sabe se a confirmação é
verdadeira. Um script dentro de uma skill precisa do terminal, e isso abriria a máquina para um agente que lê páginas da internet. Só prompt é um
conselho, que o modelo pode largar sob pressão.

**Evidência.** No teste de ponta a ponta, o modelo de mentira tenta aceitar o prato antes de saber do forno. O plugin recusa e devolve a pergunta que
falta.

**Mudaria se** outro agente, fora do Hermes, precisasse das mesmas regras. O pacote `sabor/` não importa nada do Hermes, então serviria a um
servidor MCP.

## 2. A trava fica no aceite, e não na conversa

**Escolha.** O modelo conversa livremente. O que a ferramenta controla é o aceite, e a lista de compras só existe depois dele.

**Alternativas.** Um roteiro fixo de perguntas garantiria a ordem, mas o desafio pede conversa adaptável. Bloquear frases como "compre" na
resposta seria frágil.

**Limite.** O modelo ainda pode escrever "compre creme de leite" por conta própria antes do aceite. As avaliações medem isso com a pergunta
`kitchen_first`.

## 3. Prova do que ela disse

**Escolha.** Confirmação, aceite e preço levam um trecho literal, conferido com as mensagens dela. O texto que o próprio plugin injeta e o conteúdo de
páginas não contam.

**Por quê.** O erro mais provável é o modelo preencher "sim" por ela.

**Corrigido no caminho.** A primeira versão usava a conversa atual quando não reconhecia a sessão. Como o Hermes atende todas as conversas no
mesmo processo, uma frase de uma conversa poderia valer em outra. Hoje sessão desconhecida é recusa.

## 4. Requisitos: modelo mais catálogo

**Escolha.** O modelo lista equipamentos e técnicas, e um catálogo de palavras lê o modo de preparo. Vale a união dos dois.

**Por quê.** Um alarme falso custa uma pergunta. Um forno esquecido custa a compra dela.

## 5. Memória em quatro camadas

**Escolha.** Fatos que custam dinheiro ficam em `state.json`, e o resto fica no que o Hermes já oferece.

**Evidência.** A memória do Hermes tem 2.200 e 1.375 caracteres, é texto livre e fica congelada no início da sessão. Serve para "gosta de frango".
Não serve para "restam R$ 23,40".

**Alternativas.** Um provedor de memória externo ou um banco vetorial trariam conta, chave e um segundo lugar para os mesmos fatos. Com 37
ingredientes, não há problema de busca para resolver.

**Detalhe.** O estado vivo entra na mensagem dela, e o Hermes guarda a mensagem exatamente como foi enviada. Assim o histórico só cresce e o cache
de prompt continua valendo.

## 6. Saldo recalculado, nunca guardado

**Escolha.** Estoque e orçamento são refeitos a cada leitura, aplicando os pratos aceitos, em ordem, sobre a planilha.

**Por quê.** Desistir de um prato, corrigir um preço ou informar outro rendimento dá certo sem código especial. Não existe contador para desandar.

## 7. Custo pelo uso, orçamento pela embalagem

**Escolha.** O CMV conta o que a receita usa. O orçamento conta a embalagem inteira, porque é o que ela paga no caixa. A sobra entra na despensa para
o próximo prato.

**Detalhe.** O custo por porção é arredondado para cima, para que "lucro zero" nunca esconda prejuízo.

## 8. Três opções de preço: custo em 40%, 33% e 28% do preço

**Evidência.** Fontes secundárias atribuem à Abrasel uma faixa de 25% a 40%, e um artigo do Sebrae sugere cerca de 30%. Não encontrei uma fonte
específica para delivery. Por isso o agente apresenta como opções, e não como regra, e ela pode pedir outras.

## 9. Aviso visível quando um valor não tem origem

**Escolha.** Se a resposta cita um valor que não veio de ferramenta, página ou dela, sai com um aviso, e o modelo é instruído a recalcular na
mensagem seguinte.

**Alternativas.** Segurar a resposta até corrigir tiraria o texto progressivo de todas as mensagens por causa de um caso raro. Registrar em silêncio
esconderia o erro de quem é afetado.

**Limite.** A checagem é por valor. Um número verdadeiro usado no lugar errado passa.

## 10. Lista fechada de ferramentas

**Escolha.** Só `sabor`, `web`, `skills`, `memory` e `session_search`, em todos os canais.

**Evidência.** O teste de contrato achou dois desvios entre o que eu configurei e o que o Hermes fazia:

- O Hermes traz ligado um conector de celular, que somava 16 ferramentas (contatos, localização, alarmes) mesmo com a lista explícita. O perfil
  agora o desliga.
- As ferramentas do plugin ficavam escondidas atrás da busca de ferramentas, mesmo com `defer: []`, que a documentação descreve como "manter todas
  visíveis". O perfil agora usa `enabled: off`.

Os dois casos viraram teste.

## 11. Aprendizado com aprovação

**Escolha.** O agente aprende fatos e rendimentos sozinho, porque são conferidos. Mudança nas skills espera aprovação.

**Por quê.** Uma skill alterada muda todas as conversas seguintes. Um agente que lê páginas da internet não deve reescrever o próprio procedimento
sem que alguém veja.

## 12. Modelo

**Escolha.** `claude-opus-5-5` como padrão, com `claude-sonnet-5-5` e `claude-haiku-5-5` nos mesmos cenários para comparar qualidade e custo.

**Acesso.** Chave da API. A Anthropic limita o login de assinatura aos aplicativos dela, então o perfil não usa esse caminho.

<!-- model:start -->
**Situação.** A comparação ainda não foi rodada.
<!-- model:end -->

## 13. Avaliação com cliente simulada

**Escolha.** Outro modelo faz a Dona Maria com fatos escondidos, e só responde ao que perguntam. O código corrige o que tem resposta certa. Um
modelo avaliador cuida de clareza e tom, e é medido contra 16 casos rotulados à mão.

**Por quê.** Com respostas fixas, o teste não percebe se o agente esqueceu de perguntar. Com a cliente simulada, quem não pergunta não descobre.

**Mudança de medida.** A especificação pedia nota de 1 a 5 para clareza. Troquei por perguntas de sim ou não antes de rodar qualquer avaliação:
duas pessoas concordam mais sobre "explicou a taxa?" do que sobre "nota 4 ou 5?". A meta ficou em 90% de respostas "sim".

**Limites.** Os rótulos são meus, de uma pessoa só. Cada cenário roda poucas vezes, e por isso o relatório mostra o intervalo de confiança.

## 14. Leitor de planilha próprio

**Escolha.** Menos de 70 linhas sobre a biblioteca padrão.

**Por quê.** Plugins do Hermes não instalam pacotes, e `openpyxl` não vem com ele. São duas abas simples.

## 15. Cópia descartável do perfil nos testes

**Escolha.** Cada conversa de teste usa uma cópia do perfil com nome único, apagada no fim pelo próprio Hermes.

**Corrigido no caminho.** Tentei uma raiz separada do Hermes por teste, que parecia mais limpa. O Hermes reescreveu o atalho da instalação
compartilhada para apontar para a raiz temporária, e parou de funcionar quando ela foi apagada.
