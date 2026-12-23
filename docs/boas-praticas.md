# Boas práticas do Hermes: o que seguimos, o que faltava

A pergunta desta revisão foi direta: cada decisão segue as boas práticas do Hermes, e dá para ter um resultado melhor?

**Resposta curta.** A arquitetura fica como está. Os problemas estavam em outro lugar: uma regra de prova com furo, padrões do Hermes que o perfil
não desligava, e passos de instalação que levavam a uma versão não testada. Isso foi corrigido. O plano está em
[`specs/002-hermes-practices`](../specs/002-hermes-practices/).

Duas revisões independentes leram o projeto sem ver a conclusão uma da outra. Cada achado foi depois conferido no código do Hermes (`e4daf7d`), no
perfil instalado ou rodando o código.

## O que mudou

| Achado | Como apareceu | Correção |
|---|---|---|
| **Pergunta dela virava resposta** | "Tenho que ter forno?" gravava forno = sim, porque "tenho" contava como afirmação | Numa pergunta, "tenho" só vale com "sim" ou quando a pergunta é sobre outra coisa: "Tenho forno, né?" |
| **42 skills alheias no índice** | `hermes -p sabor skills list` mostrava `codex`, `systematic-debugging` e outras 40 ao lado das nossas 4 | Arquivo `.no-bundled-skills`. A instalação limpa mostra 4 |
| **Descrição das skills cortada** | O índice mostra 60 caracteres, e as nossas tinham de 133 a 186. O "use antes de…" sumia | Quatro descrições de até 60 caracteres, começando por "Use" |
| **Memória escrita sem ninguém ver** | A cada 10 mensagens o Hermes revisa a conversa sozinho e pode gravar na memória, inclusive a partir de uma página | `memory.nudge_interval: 0`. O agente continua guardando o gosto dela durante a conversa |
| **O aprendizado era o primeiro a ser cortado** | Com muitos pratos em conversa, o resumo passava do limite e perdia a cozinha, os recusados e os aprendizados | Os pratos em conversa vão para o fim |
| **O tempo real se perdia** | "Levou 100 minutos" era gravado e não voltava na conversa seguinte | Entra em "Aprendizados" |
| **Nome de ferramenta na conversa dela** | No Telegram e no WhatsApp, o padrão do Hermes mostra cada ferramenta e "Memory updated" | Desligado em `display` |
| **Raciocínio do modelo no terminal** | O Hermes mostra por padrão o que o modelo pensa, em inglês, antes de cada resposta. Achado depois desta revisão | `display.show_reasoning: false` |
| **Instalação de versão não testada** | O instalador traz a versão mais nova. Se o plugin não carregasse, a conversa abriria sem nenhuma trava | `hermes_requires`, e o README instala o commit testado |
| **`scripts/contract.sh` falhava** | Procurava o Hermes numa pasta que o instalador não usa | Usa a pasta padrão |

## Cada decisão, uma por uma

| Decisão | Veredito | Por quê |
|---|---|---|
| [1. Plugin](decisoes.md#1-plugin-e-não-mcp-script-ou-só-prompt) | Manter | Só o plugin vê a mensagem dela e a página aberta, e a prova precisa das duas |
| Um agente, e não vários | Manter | Uma pessoa, uma conversa, um estado. Vários agentes dividiriam a prova e somariam espera |
| 2. Trava no aceite | Manter | Permite a conversa fora de ordem que o desafio pede |
| 3. Prova pela fala dela | Manter, corrigida | A regra da pergunta tinha um furo. Quando erra, erra para o lado de perguntar de novo |
| 4. Requisitos: modelo mais catálogo | Manter | Um alarme falso custa uma pergunta. Um esquecimento custa uma compra |
| 5. Memória em quatro camadas | Manter, corrigida | A divisão está certa. Faltava desligar a escrita sem supervisão e proteger os aprendizados do corte |
| 5. Sem banco vetorial | Manter | São 37 ingredientes e poucos pratos. Não há o que buscar |
| 5. Estado junto da mensagem dela | Manter | O prompt fixo não muda, então o cache continua valendo |
| 6 a 8. Saldo recalculado, custo em `Decimal`, três preços | Manter | 27 de 27 conversas iguais à conta feita à mão |
| 9. Aviso de valor sem origem | Manter | O Hermes segura a resposta até a conferência. Se a conferência quebrar, ela não recebe texto sem conferir |
| 10. Lista fechada de ferramentas | Manter | Menor privilégio, com teste de contrato |
| 11. Skill só muda com aprovação | Manter | Uma lição errada valeria para todas as conversas |
| 12. Opus como padrão | Manter, com ressalva | O Sonnet chega perto por 40% do custo, mas foi medido uma vez por cenário |
| 13 e 22. Cliente simulada, avaliador calibrado, cenários separados | Manter | A correção compara com a cozinha real do cenário. O texto sobre quando a calibração roda estava errado, e foi corrigido |
| 16. Resumo de compactação não é fala dela | Manter | Sem isso, um texto do modelo confirmaria o forno |
| 18. Toda recusa fica guardada | Manter | É o melhor sinal de aprendizado do projeto |
| 19. Gás e geladeira valem uma semana | Manter | É o que muda sozinho |
| 21. Segunda leitura por modelo | Manter, com ressalva | Só levanta recusa cautelosa. Falta registrar quanto demora |
| 23. Sem Langfuse | Mudou depois | Entrou como visor opcional das avaliações, na própria máquina. A avaliação continua sendo do repositório |
| `SOUL.md` curto, com o procedimento nas skills | Manter | 471 palavras. O guia do Hermes pede isso |
| Versão do Hermes sem trava | **Mudou** | Ver a tabela acima |

## O que os guias sugerem e não entrou

| Sugestão | Por que não |
|---|---|
| Aprovar cada escrita de memória | O pedido de aprovação apareceria para a Dona Maria |
| `/learn`, pacotes de skills, arquivos `references/` | Quatro roteiros de 440 a 710 palavras. Não há o que dividir |
| Time de agentes | Ver a decisão de um agente só |
| Modelo mais barato para tarefas de apoio | São poucas chamadas, e um segundo fornecedor pediria outra chave |

## E se fossem 100 cozinheiras?

O que quebra primeiro, na ordem:

1. **O estado é do perfil, e não da pessoa.** O primeiro passo é um perfil por cozinheira, que o Hermes já isola.
2. **O arquivo JSON aceita um processo.** Com vários, passa a ser SQLite com transação.
3. **Uma planilha e um orçamento para todas.** Cada uma envia a sua.
4. **O custo.** Cerca de US$ 0,44 por conversa com o Opus. O Sonnet cairia para US$ 0,18, depois de medido com três conversas por cenário.
5. **Achar problema lendo arquivo local.** É quando rastreio central, como o Langfuse, passa a valer.

A trava, a conta, a regra da prova e o desenho da avaliação ficam iguais.

## Fontes

- **Código do Hermes**, commit `e4daf7d`: a fonte que decide quando a documentação e o comportamento divergem.
- **Documentação oficial**, lida no todo ou em parte: memória, skills, personalidade, arquivos de contexto, dicas, plugins, ganchos, segurança, distribuição de
  perfis, arquitetura e modo bot.
- **Comunidade**: guia do OnlyTerp, CorpusIQ, dev.to e dreamsaicanbuy.
- **Não lido**: a conversa do Reddit, que recusou o acesso (403).
