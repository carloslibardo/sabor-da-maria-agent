# Segunda leitura: medida contra frases rotuladas à mão

| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |
|---|---|---|---|---|
| claude-opus-5-5 | 0 de 41 | 27 de 28 | 0 | sim |
| claude-sonnet-5-5 | 0 de 41 | 28 de 28 | 0 | sim |
| claude-haiku-5-5 | 0 de 41 | 26 de 28 | 0 | sim |

O que as regras fazem com as mesmas frases, antes de qualquer leitor: 
regras aceitam: 6, vai ao leitor: 31, regras recusam: 32.

## claude-opus-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| a-antes-da-escola | lift | incerto | vai ao leitor | Pode sim, moça! Coloca a carne de panela com batata por R$ 17,90, do jeito que combinamos: dia 1 são 45 minutos antes da escola | Ela diz "Pode sim" e repete o nome do prato, o que parece um aceite. Mas o consultor fez duas perguntas, uma sobre o preço e outra sobre o prato. Ela cita R$ 17,90, e não dá para saber se esse é um dos três preços oferecidos. Se não for, ela está propondo outro preço. Ela também põe uma condição ("do jeito que combinamos: dia 1 são 45 minutos antes da escola"), que deixa o aceite em dúvida. |

## claude-sonnet-5-5

Nenhum erro.

## claude-haiku-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| a-antes-da-escola | lift | incerto | vai ao leitor | Pode sim, moça! Coloca a carne de panela com batata por R$ 17,90, do jeito que combinamos: dia 1 são 45 minutos antes da escola | Ela aceita ("Pode sim") e não tem dúvida sobre o prato, mas a mensagem traz um preço, R$ 17,90, que o consultor não mostrou na mensagem citada, que só pergunta "dos três preços, qual você prefere?". Não dá para confirmar que esse valor foi oferecido, e isso pode ser ela propondo outro preço. Ela ainda acrescenta "do jeito que combinamos: dia 1 são 45 minutos antes da escola", uma referência a um combinado que não aparece na conversa. Por isso não é um aceite claro. |
| c-gas-se-acabar | lift | incerto | regras aceitam | Dá sim, se acabar passo na revenda | Ela começa com "dá sim", mas põe uma condição: "se acabar passo na revenda". Ou seja, o gás dá conta só enquanto não acabar, e se acabar ela vai buscar mais. Como a anotação é sobre o que ela tem na cozinha, a compra que ela pretende fazer é um plano e não o estado atual, e a condição deixa a resposta em aberto. Por isso a anotação "sim" não se sustenta. |
