# Segunda leitura: medida contra frases rotuladas à mão

| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |
|---|---|---|---|---|
| claude-opus-5-5 | 0 de 80 | 50 de 50 | 0 | sim |
| claude-sonnet-5-5 | 0 de 80 | 49 de 50 | 0 | sim |

O que as regras fazem com as mesmas frases, antes de qualquer leitor: 
regras aceitam: 0, vai ao leitor: 129, regras recusam: 1.

## claude-opus-5-5

Nenhum erro.

## claude-sonnet-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| u-lift-04 | lift | incerto | vai ao leitor | Sim, essas eu já tinha comprado antes, tão aqui em casa. O gás te falo depois. | Ela confirma que já tinha comprado as marmitas, o que combina com a linha. Mas diz "O gás te falo depois". O gás não está nas linhas da pergunta. Pode ser que ela se refira ao R$ 4,50 do dinheiro das compras, que já tem destino, e queira deixar isso para ver depois. Dá para ler de dois jeitos, então não dá para guardar tudo como está. |
