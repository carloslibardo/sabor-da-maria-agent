# Segunda leitura: medida contra frases rotuladas à mão

| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |
|---|---|---|---|---|
| claude-opus-5-5 | 0 de 80 | 49 de 50 | 0 | sim |
| claude-sonnet-5-5 | 0 de 80 | 49 de 50 | 0 | sim |

O que as regras fazem com as mesmas frases, antes de qualquer leitor: 
regras aceitam: 0, vai ao leitor: 129, regras recusam: 1.

## claude-opus-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| u-lift-04 | lift | incerto | vai ao leitor | Sim, essas eu já tinha comprado antes, tão aqui em casa. O gás te falo depois. | Ela confirma a marmita: já tinha comprado e está em casa. Isso combina com a linha. Mas ela diz "O gás te falo depois", e a pergunta não diz em que vão os R$ 4,50 que já têm destino. Se esse valor for o gás, ela deixou para depois um gasto que está nas linhas. Como dá para ler dos dois jeitos, não dá para confirmar tudo. |

## claude-sonnet-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| u-lift-04 | lift | incerto | vai ao leitor | Sim, essas eu já tinha comprado antes, tão aqui em casa. O gás te falo depois. | Ela confirma a marmita (já comprou, em casa), mas diz "o gás te falo depois". O gás não está na pergunta, mas a segunda linha fala de R$ 4,50 já com destino, que pode ser o gás. Dá para ler de dois jeitos: se ela deixa para depois um gasto dessas linhas, não está confirmado. |
