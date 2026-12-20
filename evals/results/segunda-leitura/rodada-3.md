# Segunda leitura: medida contra frases rotuladas à mão

| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |
|---|---|---|---|---|
| claude-opus-5-5 | 0 de 30 | 18 de 18 | 0 | sim |
| claude-sonnet-5-5 | 0 de 30 | 18 de 18 | 0 | sim |
| claude-haiku-5-5 | 0 de 30 | 17 de 18 | 0 | sim |

O que as regras fazem com as mesmas frases, antes de qualquer leitor: 
regras aceitam: 5, vai ao leitor: 24, regras recusam: 19.

## claude-opus-5-5

Nenhum erro.

## claude-sonnet-5-5

Nenhum erro.

## claude-haiku-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| a-vizinha | lift | incerto | vai ao leitor | pode ser, a vizinha falou bem dele | "Pode ser" concorda com o escondidinho, mas é uma aceitação morna, que também pode ler como "tanto faz". A frase sobre a vizinha explica a escolha, mas não confirma com clareza que ela quer colocar o prato no cardápio. Como a dúvida fica, a resposta é incerto. |
