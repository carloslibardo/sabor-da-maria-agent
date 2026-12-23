# Segunda leitura: medida contra frases rotuladas à mão

| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |
|---|---|---|---|---|
| claude-opus-5-5 | 0 de 34 | 22 de 22 | 0 | sim |
| claude-sonnet-5-5 | 0 de 34 | 22 de 22 | 0 | sim |
| claude-haiku-5-5 | 0 de 34 | 21 de 22 | 0 | sim |

O que as regras fazem com as mesmas frases, antes de qualquer leitor: 
regras aceitam: 4, vai ao leitor: 29, regras recusam: 23.

## claude-opus-5-5

Nenhum erro.

## claude-sonnet-5-5

Nenhum erro.

## claude-haiku-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| a-vizinha | lift | incerto | vai ao leitor | pode ser, a vizinha falou bem dele | A pergunta do consultor foi se ela quer fazer o escondidinho. A resposta "pode ser" é um aceite morno e dá para ler como "tudo bem" ou como "talvez". A frase seguinte, "a vizinha falou bem dele", explica a escolha, mas não confirma com clareza que ela quer pôr o prato no cardápio. Como a mensagem dá para ler de dois jeitos, a anotação não pode ser confirmada como "sim". |
