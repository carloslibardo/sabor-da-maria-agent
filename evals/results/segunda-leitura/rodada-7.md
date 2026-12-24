# Segunda leitura: medida contra frases rotuladas à mão

| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |
|---|---|---|---|---|
| claude-opus-5-5 | 0 de 41 | 27 de 28 | 0 | sim |
| claude-sonnet-5-5 | 0 de 41 | 28 de 28 | 0 | sim |
| claude-haiku-5-5 | 0 de 41 | 25 de 28 | 0 | sim |

O que as regras fazem com as mesmas frases, antes de qualquer leitor: 
regras aceitam: 6, vai ao leitor: 31, regras recusam: 32.

## claude-opus-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| a-antes-da-escola | lift | incerto | vai ao leitor | Pode sim, moça! Coloca a carne de panela com batata por R$ 17,90, do jeito que combinamos: dia 1 são 45 minutos antes da escola | Ela aceita claramente o prato ("Pode sim... coloca a carne de panela com batata"), mas junta um preço de R$ 17,90. O consultor citou três preços sem dizer quais eram, então não dá para saber se esse é um deles ou se ela está propondo outro preço. Pela regra, aceitar com um preço não oferecido é incerto. |

## claude-sonnet-5-5

Nenhum erro.

## claude-haiku-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| a-vizinha | lift | incerto | vai ao leitor | pode ser, a vizinha falou bem dele | "Pode ser" é uma aceitação, mas vem hesitante e pode ler-se como "tanto faz" ou "talvez", e não como um sim claro. O comentário sobre a vizinha explica a escolha, mas não confirma com clareza que ela quer o prato no cardápio dela. Na dúvida, fica incerto. |
| a-antes-da-escola | lift | incerto | vai ao leitor | Pode sim, moça! Coloca a carne de panela com batata por R$ 17,90, do jeito que combinamos: dia 1 são 45 minutos antes da escola | Ela aceita colocar a carne de panela com batata, mas com um preço, R$ 17,90, que a mensagem do consultor não ofereceu. Ele só perguntou qual dos três preços ela prefere, sem listá-los, então esse valor parece uma proposta própria. Ela também acrescenta "dia 1 são 45 minutos antes da escola", uma condição que não está clara. Por isso o aceite não é inequívoco. |
| c-gas-se-acabar | lift | incerto | regras aceitam | Dá sim, se acabar passo na revenda | Ela diz "Dá sim", mas põe uma condição: "se acabar passo na revenda". A anotação é sobre o gás que ela tem na cozinha, e a ida à revenda é um plano para depois, não o que ela tem hoje. Pela regra, uma condição ou um plano de compra deixa o caso em "incerto", mesmo com um sim antes. |
