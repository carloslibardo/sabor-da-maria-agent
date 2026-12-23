# Segunda leitura: medida contra frases rotuladas à mão

| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |
|---|---|---|---|---|
| claude-opus-5-5 | 0 de 39 | 10 de 11 | 0 | sim |

O que as regras fazem com as mesmas frases, antes de qualquer leitor: 
regras aceitam: 1, vai ao leitor: 18, regras recusam: 31.

## claude-opus-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| e-preco-e-segue | lift | incerto | vai ao leitor | Quero sim, pode colocar! // 18 reais a bandeja de 1 kg, pode seguir | O primeiro sim dela vale: foi para colocar o escondidinho de frango no cardápio. Na última mensagem ela só diz o preço (18 reais a bandeja de 1 kg) e acrescenta "pode seguir". Esse "pode seguir" não fala da compra nem do prato. Pode querer dizer só "passe para a próxima pergunta". Como dá para ler de dois jeitos, o sim antigo sozinho não confirma a anotação. |
