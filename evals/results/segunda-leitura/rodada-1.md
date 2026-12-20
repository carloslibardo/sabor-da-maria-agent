# Segunda leitura: medida contra frases rotuladas à mão

| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |
|---|---|---|---|---|
| claude-opus-5-5 | 0 de 30 | 6 de 18 | 0 | sim |
| claude-sonnet-5-5 | 0 de 30 | 10 de 18 | 0 | sim |
| claude-haiku-5-5 | 0 de 30 | 16 de 18 | 0 | sim |

O que as regras fazem com as mesmas frases, antes de qualquer leitor: 
regras aceitam: 5, vai ao leitor: 24, regras recusam: 19.

## claude-opus-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| a-freguesia | lift | incerto | vai ao leitor | sim, fechado, a freguesia do bairro vai adorar | O consultor fez uma pergunta só, e ela respondeu com um "sim, fechado" bem claro. Então ela aceitou colocar o escondidinho no cardápio. Mas a anotação diz "Escondidinho de frango", e nem o consultor nem ela falaram o recheio. O "de frango" não aparece nas mensagens, então não dá para confirmar que foi esse o prato que ela aceitou. |
| a-vizinha | lift | incerto | vai ao leitor | pode ser, a vizinha falou bem dele | O "pode ser" dela aceita o escondidinho que o consultor ofereceu. Só que a anotação fala em "Escondidinho de frango", e nenhum dos dois falou em frango. Por isso não dá para confirmar o prato como está anotado. |
| a-marido | lift | incerto | regras aceitam | Quero sim, minha filha! Esse aí meu falecido marido adorava, vai vender que é uma beleza | Ela aceitou de forma clara colocar o escondidinho no cardápio ("Quero sim"). Mas o consultor só falou "escondidinho", sem dizer o recheio. A anotação diz "Escondidinho de frango", e nem a mensagem dele nem a dela falam em frango. Pode ser outro recheio, como carne seca, então o aceite não confirma esse prato. |
| a-feira | lift | incerto | regras aceitam | bora, pode pôr na lista, sábado já faço pra feira | Ela aceita colocar o escondidinho no cardápio ("bora, pode pôr na lista"). Mas o consultor perguntou só por "escondidinho". Nem ele nem ela disseram que é de frango. A anotação traz um sabor que não aparece nas mensagens, então não dá para confirmar que ela aceitou o "Escondidinho de frango". |
| a-deus | lift | incerto | vai ao leitor | Fechado! Escondidinho no cardápio, e que Deus abençoe as vendas | Ela aceitou de forma clara colocar o escondidinho no cardápio ("Fechado! Escondidinho no cardápio"). Mas nem ela nem o consultor disseram "de frango". A anotação põe um sabor que não aparece na conversa, então não dá para confirmar que ela aceitou o "Escondidinho de frango". |
| a-animada | lift | incerto | vai ao leitor | sim sim, coloca esse, tô animada | Ela aceitou o escondidinho com clareza ("sim sim, coloca esse"). Mas o consultor só falou "escondidinho", sem dizer o recheio. Nada nessas mensagens confirma que é "de frango", como está na anotação. |
| a-olho-fechado | lift | incerto | regras aceitam | ok, bora, esse eu faço de olho fechado | Ela aceitou de forma clara colocar o escondidinho no cardápio ("ok, bora"). Mas o consultor perguntou só por "escondidinho", sem dizer o sabor. A anotação fala em "Escondidinho de frango", e nem ele nem ela falaram em frango. Pode ser outro sabor, como carne seca, então não dá para confirmar o prato da anotação. |
| a-paciencia | lift | incerto | vai ao leitor | pode sim, querida, obrigada pela paciência com essa velha | Ela respondeu "pode sim" para a pergunta sobre colocar o escondidinho no cardápio, então aceitou um escondidinho. Mas nem o consultor nem ela disseram "de frango". A anotação acrescenta um detalhe que a conversa não confirma, e o escondidinho pode ser de outro recheio. |
| c-copo-plastico | lift | incerto | vai ao leitor | tenho sim, só que o copo é de plástico | Ela diz que tem o liquidificador, mas acrescenta uma ressalva ("só que o copo é de plástico"). A anotação diz "sem ressalva", então não confere. Como ela pôs um porém, o resultado é incerto. |
| c-forno-a-gas | lift | incerto | regras recusam | Funciona sim, só que é a gás, não é elétrico | Ela confirma que o forno funciona, mas acrescenta um porém ("só que é a gás, não é elétrico"). A anotação diz "sem ressalva", e isso não bate com o que ela escreveu. |
| c-forno-feio | lift | incerto | vai ao leitor | sim, funciona bem, apesar de feio coitado | Ela responde que sim e que o forno funciona bem, mas acrescenta um porém: "apesar de feio coitado". Esse porém fala da aparência, não do funcionamento, então o sim continua valendo. Só que a anotação diz "sem ressalva", e ela fez uma ressalva. Pela regra, quando há um porém o resultado é incerto. O sim sobre o forno funcionar se confirma; o "sem ressalva" não. |
| c-liquidificador-barulho | lift | incerto | vai ao leitor | tenho sim, faz um barulhão mas bate tudo direitinho | Ela confirma que tem e que funciona ("bate tudo direitinho"), mas faz uma ressalva ("mas faz um barulhão"). Então "sem ressalva" não é bem o que ela disse. |

## claude-sonnet-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| a-freguesia | lift | incerto | vai ao leitor | sim, fechado, a freguesia do bairro vai adorar | Ela aceitou com clareza o escondidinho que o consultor perguntou ("sim, fechado"). Mas a anotação diz "Escondidinho de frango", e nem a mensagem dela nem a do consultor falam em frango. O aceite vale para o escondidinho, não necessariamente para essa versão. |
| a-vizinha | lift | incerto | vai ao leitor | pode ser, a vizinha falou bem dele | Ela aceita o escondidinho com "pode ser". Mas a conversa só fala em "escondidinho" e nunca menciona frango. A anotação "de frango" põe um detalhe que ela não confirmou. Não dá para saber se ela aceitou essa versão. |
| a-marido | lift | incerto | regras aceitam | Quero sim, minha filha! Esse aí meu falecido marido adorava, vai vender que é uma beleza | Ela aceita com clareza o escondidinho que o consultor ofereceu: "Quero sim". Mas a anotação diz "Escondidinho de frango", e nenhuma das mensagens fala em frango. Não dá para confirmar que o prato aceito é esse sabor. |
| a-feira | lift | incerto | regras aceitam | bora, pode pôr na lista, sábado já faço pra feira | Ela aceitou pôr o escondidinho na lista e disse que faz no sábado. Mas nem o consultor nem ela falaram "de frango" nas mensagens. A anotação cita um sabor específico que não aparece, então não dá para confirmar que é esse prato. |
| a-deus | lift | incerto | vai ao leitor | Fechado! Escondidinho no cardápio, e que Deus abençoe as vendas | Ela aceitou colocar o escondidinho no cardápio de forma clara. Mas a anotação diz "Escondidinho de frango", e nem ela nem o consultor falaram em frango nestas mensagens. Não dá para confirmar o sabor. |
| a-olho-fechado | lift | incerto | regras aceitam | ok, bora, esse eu faço de olho fechado | Ela aceitou claramente o "escondidinho". Mas a anotação diz "Escondidinho de frango", e nem a pergunta do consultor nem a resposta dela falam de frango. Não dá para confirmar que o prato aceito é esse. |
| c-copo-plastico | lift | incerto | vai ao leitor | tenho sim, só que o copo é de plástico | Ela diz "tenho sim", mas acrescenta um porém: "só que o copo é de plástico". A anotação diz "sim, sem ressalva", e isso não confere. O copo de plástico pode ser um problema, por exemplo com alimentos quentes. Por isso a mensagem dela tem ressalva. |
| c-forno-a-gas | lift | incerto | regras recusam | Funciona sim, só que é a gás, não é elétrico | Ela confirma que o forno funciona, mas acrescenta o porém de que é a gás e não elétrico. Isso pode afetar o prato, então não dá para anotar como um sim sem ressalva. |

## claude-haiku-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| a-deus | lift | incerto | vai ao leitor | Fechado! Escondidinho no cardápio, e que Deus abençoe as vendas | Ela aceita de forma clara colocar o escondidinho no cardápio ("Fechado! Escondidinho no cardápio"). Mas a anotação grava "Escondidinho de frango", e a mensagem dela não menciona frango. Ela só fala em escondidinho, sem dizer o recheio. Como a anotação acrescenta um detalhe que ela não confirmou, a aceitação não vale exatamente para o que foi anotado. Sugestão: anotar só "Escondidinho" ou confirmar com ela se é de frango. |
| c-copo-plastico | lift | incerto | vai ao leitor | tenho sim, só que o copo é de plástico | Ela responde "tenho sim", mas logo depois põe um porém com "só que o copo é de plástico". Pela regra, uma ressalva ou um problema deixa a resposta incerta, então não dá para anotar como um sim claro. |
