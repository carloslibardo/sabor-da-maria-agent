"""Does what she wrote prove what the model wants to save?

Finding her words in the conversation is not enough: "não tenho forno" contains "tenho forno". These rules look at the
subject, the direction (yes, no, broken, unsure), the number, and what she wrote later. When they are in doubt they refuse,
because asking once more is cheap and buying for a dish she cannot cook is not.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, replace
from decimal import Decimal
from itertools import pairwise

from . import catalog, pantry
from .catalog import Subject
from .text import brl, cents_joined, money_in, norm, numbers_in, plain_speech

SHORT_ANSWERS = 2  # facts that one answer without a subject ("sim", "dá") may confirm

_NEGATION = re.compile(
    r"\b(nao|naum|n|nunca|sem|nem|nada|jamais|nenhum\w*|falt\w+|acabou|num (tenho|tem|sei|da|cabe|funciona))\b"
)
_WITHOUT = re.compile(r"\bsem (?:(?:o|a|um|uma) )?\w+")  # "sem forno eu faço na panela" names the way around
_NOT_A_PROBLEM = (  # what follows may be "trocar o botijão", so only the end of the clause makes it harmless
    r"nao (?:e|eh|vai ser) (?:um |nenhum )?problema(?: nenhum| algum)?(?: (?:pra|para) (?:mim|gente|a gente|nos))?"
    r"(?: nao| hoje| agora| (?:esta|essa) semana)*"
)
_NO_PROBLEM = re.compile(rf"\b{_NOT_A_PROBLEM}$")
_NONE_OF = re.compile(r"^(?=(?:nenhum|algum))")  # "não é problema, nenhuma funciona": the second clause has a no of its own
_HARMLESS = re.compile(
    r"\b((sem|nao tem|nao tenho|nao da|nunca deu|nunca tive) (nenhuma? )?(problemas?|medo|duvidas?|erro|dificuldades?|defeito|restric\w+|limites?|aperto)( nenhum\w?| algum\w?)?"
    r"|nao (tenho|tem|sobra\w?|consigo|posso|passa|da) (de )?mais (do )?(que|de)(?= (\d+|uma?|dois|duas|tres|quatro|meia|trinta|quarenta|cinquenta|sessenta)\b)"
    rf"|{_NOT_A_PROBLEM}(?=$| cozinhar\b)"
    r"|(sem|nao|nunca) (costuma\w? )?(cai|cair|caem|caiu|falha|falham|falhar|falhou|falta|faltar|faltou|talh(a|ou|ei)|empelot(a|ou|ei)|queim(a|ei)|desand(a|ou)|apag(a|am|ou)|vaz(a|am|ou))( nada)?|(nao|nunca) (fico|ficamos|fica) sem|(sem|(nao|nunca) deix[oa]) (deixar )?(ferver|talhar|empelotar|queimar|grudar|desandar)|nao vejo a hora)\b( nao(?! \w))?"  # "não cai não"
)
_BROKEN = re.compile(
    r"\b(queimou|queimad[oa]s?|queimando|quebrou|quebrad[oa]s?|quebrando|estragou|estragad[oa]s?|pifou|pifad[oa]s?|parou|parad[oa]s?"
    r"|defeito|restric(?:ao|oes)|falhando|vazando|acabando|no fim|cai|caindo|oscila\w*)\b"
)
_RUNS_OUT = re.compile(  # "o gás dura esse dia", "dura até amanhã": what lasts a day is ending. It can still be a way around, never a yes
    r"\bdura[rm]? (?:pouco|(?:(?:so|apenas|ainda|mais|por|ate|um|uns|uma|umas|esse|este|essa|esta|dois|duas|tres|\d+) )+(?:dias?|amanha|hoje|semana))\b"
)
_UNSURE = re.compile(
    r"\b(acho|talvez|nao sei|sei la|sera que|quem sabe|depende|mais ou menos|deve|queria|gostaria|se eu|e se|se der"
    r"|vou (ver|comprar|pedir)|preciso (ver|comprar|pedir))\b"
)
_YES = re.compile(
    r"\b(sim|tenho|temos|tem|uso|usamos|funciona\w*|da (conta|certo|sim|pra|para)|aguenta\w*|sobra\w*|cabe\w*|claro|certeza|ja fi[zs]\w*"
    r"|faco|fazemos|fazia|sei|consigo|conseguimos|costumo|sempre|domino|aprendi|isso|pode|posso|ok|okay|beleza|blz|tranquil\w+|bom|boa"
    r"|bons|boas|otim[oa]s?|nov[oa]s?|novinh[oa]s?|certinh[oa]|normal|firme|forte|perfeit\w+|encanado)\b|^(mas )?(da|e)$"
)
_YES_TO = {  # yes for this subject only
    "gas": re.compile(r"\bchei[oa]s?\b"),
    "espaco_geladeira": re.compile(r"\bvazi[oa]\b"),
    "energia": re.compile(r"\b(nao|nunca) (cai|caiu|falha|falhou|desarma)\b"),
}
_NO_TROUBLE = re.compile(
    r"\b(nunca (deu|tive)|sem|nao (tem|tenho)) (nenhuma? )?(problemas?|defeito|restric\w+|limites?|aperto)\b"
)
_NO_ROOM = re.compile(
    r"\b(chei[oa]|lotad[oa]|abarrotad[oa]|encheu|pouc[oa]|pouquinho|apertad[oa]|so (tem|cabe\w*|sobra|um|uma|\d+)|so (pra|para) (\d+|um|uma|dois|duas)|\d+( \w+)? so|espaco so|cabe\w* (so )?(umas )?(duas|dois|tres|[1-3])|cabe\w* (so )?(um|uma) (marmit|porc|pote)\w*)\b"
)
_KNOWS_HOW = re.compile(
    r"\b(fac\w+|fazemos|fazia|fiz\w*|fez|sei(?! que)|sabemos|costumo|consigo|domino|aprendi|frit(o|ei|amos)|empan(o|ei|amos)|sov(o|ei|amos)"
    r"|abr(o|i)|desoss(o|ei)|temper(o|ei)|bato|bati|sel(o|ei)|acert(o|ei)|enrol(o|ei)|cozinh(o|ei)|trabalhei)\b"
)
_BOUGHT = re.compile(
    r"\b(pront[oa]s?|comprad[oa]s?|(compro|compramos)(?!.*\bfac)|(de|do|no) pacote|de (caixinha|lata|mercado)|congelad[oa]s?)\b"
)
_LEFT_READY = re.compile(r"\bdeix\w+ (\w+ ){0,2}pront[oa]s?\b")  # she makes it ahead
_CLAIM = re.compile(r"\b(tenho|temos|uso|usamos|ja fi[zs]\w*|faco|fazemos|consigo|sim)\b")
_HAVE_TO = re.compile(r"\b(tenho|temos) (que|de)\b")  # "tenho que ter forno?" claims nothing
# What may follow a claim in a question: a tag ("né?", "viu?") or something else that she asks ("serve?", "precisa de mais?").
_ASKS_BESIDES = re.compile(
    r"\b(ne|viu|sabia|ta|ok|okay|certo|beleza|tudo bem|tem problema|faz mal|serv\w+|pod\w+|posso|da (certo|pra|para)|basta|vale"
    r"|precis\w+|quer\w*|vou|vamos|bora|qual|quais|que|e ai)\b"
)
_HOW = re.compile(
    r"\b(como|quando|quant[oa]s?)\b"
)  # "uso forno, quanto tempo?" asks for the recipe; "tenho forno, quanto tempo?" tells
_ACCEPT = re.compile(
    r"\b(aceito|aceitamos|quero|queremos|topo|bora|vamos|vou (fazer|querer|de|com|levar)|fechado|fechou|combinado|partiu)\b"
)
_AGREES = re.compile(
    r"\b(tudo bem|serve|fechado|combinado|topo|aceito|vamos (assim|fazer|sim)|(vou fazer|faco) (assim|hoje|desse jeito)|certo|claro|perfeito|ta bom)\b"
)
_DOES_IT = re.compile(
    r"\b(sem|fac\w+|fazemos|fiz\w*|funciona\w*|da (certo|pra|para|conta)|consigo|uso|costumo|pode|sim|topo|aceito)\b"
)
_GO_AHEAD = re.compile(r"\b(sim|pode|isso|claro|certeza|perfeito|beleza|blz|ok|okay|bom|otimo|certo|show|manda|mande)\b")
_PRICE_TALK = re.compile(r"\b(precos?|valor(es)?|contas?|lucr\w+|ganh\w+|quanto( \w+){0,3} (sobra\w*|receb\w+|cobr\w+))\b")
_TO_SEE = re.compile(r"\b(ver|mostr\w+|saber|calcul\w+|explic\w+|qual|quais|fazer (a|as|uma|umas) contas?)\b")
_TO_TAKE = re.compile(r"\b(cardapio|fazer(?! (a|as|uma|umas) contas?\b)|faco|coloc\w+|aceit\w+)\b")
_OFFERS = re.compile(r"\b(quer|queria|gostaria|posso|podemos|vamos|topa|aceita|que tal)\b")
# All that an offer of a dish may have besides its name. "Anotar", "lista", "receita" or a number make it a question about a step.
_IN_AN_OFFER = set(
    "quer queria gostaria posso podemos vamos topa aceita que tal voce senhora a o os as um uma de do da no na em pra para com e entao ja agora"
    " mesmo tambem fazer vender colocar botar por fechar compra cardapio prato esse essa este esta ele ela seu sua hoje amanha sexta sabado domingo semana desta dessa".split()
)
_THIS_ONE = re.compile(r"\b(ess[ea]|est[ea])\b")
_OFFER = re.compile(r"\b(prato|receita|fazer|fazemos|cardapio|lista|compras?)\b")
_PICK = re.compile(
    r"\b(quero|prefiro|vou|fico|escolho|meio|primeir[oa]|segund[oa]|terceir[oa]|ultim[oa]|mais (barat|car|baix|alt)[oa]|ess[ea]|sim|isso|pode)\b"
)
_DECIDES = re.compile(r"\b(quero|prefiro|vou|fico|escolho|pode ser)\b")
_LEAVES_IT = re.compile(r"\bdeix[ae]\w*\b((?: (?!eu\b)\S+){0,5}?) (?:pra|para) la\b")  # "deixa 14,90 pra lá"
_LEFT_BEFORE = re.compile(r"\b(?:a|o|as|os|essa|esse|essas|esses|minha|meu)((?: \w+){1,4})$")  # "a conta do gás deixa pra lá"
_NOTHING_ELSE = set(  # what she leaves is the offer itself: "deixa isso pra lá", "deixa essa ideia pra lá"
    "isso isto esse essa este esta ele ela tudo prato receita ideia historia negocio coisa proposta sugestao cardapio preco valor"
    " o a os as um uma de do da no na por reais real r mesmo mesma entao mas ja so".split()
)
_BROWSING = re.compile(
    r"\b(quero|queremos|vamos|vou|bora) (\w+ )?(ver|saber|pensar|outr[oa]s?|trocar|mudar|entender|perguntar|olhar|conhecer|desistir)\b"
    r"(?! (a |as |essa )?(lista|compras?)\b)|\boutr[oa]s? (opc\w+|receitas?|pratos?|coisas?|ideias?)\b"
    r"|\b(primeiro|antes) (me|quero|preciso|vamos|de)\b"
)
_FIRM = re.compile(r"\b(aceito|aceitamos|topo|fechado|fechou|combinado)\b")
_WISH = re.compile(r"\b(?:quero|queremos|aceito|aceitamos|topo|prefiro|bora|vamos|vou)\b(.*)")
# What may follow "quero" and still mean this dish. Anything else is another wish: "quero cancelar", "quero lasanha".
_WISH_FILLER = set(
    "quero queremos aceito aceitamos topo prefiro bora vamos vou a o as os um uma de do da no na e com pra para por sim muito demais ja eu nos"
    " em entao la mesmo mesma agora hoje amanha tambem so ai logo fazer vender cozinhar preparar comprar comecar testar experimentar tentar provar"
    " querer levar ficar ir ver gostei adorei maria".split()
)
_WISH_FOR_IT = set(
    "esse essa este esta isso isto nessa nesse ele ela dele dela aquele aquela prato receita lista compra compras pedido porcao porcoes mercado"
    " favor primeiro primeira segundo segunda ultimo ultima desse dessa receitas cardapio colocar frente encomenda sexta sabado domingo semana"
    " que vem grande seguir continuar ingredientes coisas tudo arriscar querida moca pode mandar manda mande fechar anotar fechado pouco".split()
)
# Her routine, and praise for the price: neither is a doubt about the dish. The reader still has the last word on them.
_HER_DAY = r"(?:escola|aula|creche|trabalho|servico|almoco|janta|jantar|missa|culto|meio dia)"
_HER_FAMILY = r"(?:criancas?|menin[oa]s?|filh[oa]s?|net[oa]s?|marido|pequen[oa]s)"
_BEFORE_HER_DAY = re.compile(
    rf"\bantes (?:(?:da|do|das) {_HER_DAY}|de (?:ir|sair|levar|buscar|deixar)\b(?: \w+){{0,4}} (?:(?:a|o|pra|para|na|no) )?{_HER_DAY}"
    rf"|de (?:ir )?trabalhar|de sair(?: de casa)?|de (?:levar|buscar) (?:(?:os|as|o|a|meus|minhas|meu|minha) )*{_HER_FAMILY}"
    rf"|d[aeo]s? (?:(?:os|as|o|a|meus|minhas|meu|minha) )*{_HER_FAMILY} (?:acord|levant|cheg)\w+"
    r"|das (?:\d+|sete|oito|nove|dez|onze)(?: ?h| horas)?)\b"
)
# "antes do almoço me mostra a conta": what comes before is something that she asks for, and not the cooking.
_ASKS_A_FAVOUR = re.compile(
    r"\bme (?:mostr|lembr|avis|explic|diz|diga|fal|lig|cham|cont|pergunt)\w*|\bme (?:passa|manda) (?:a|as) contas?\b"
)
_FAIR_PRICE = re.compile(
    r"\bacho (?:que )?(?:(?:e|ta|esta|ficou) )?(?:r (?:\d+ )+)?(?:(?:um|o|esse|este) )?"
    r"(?:(?:bom|otimo) (?:(?:o|esse|este) )?(?:preco|valor)|(?:preco|valor) (?:(?:e|ta|esta|ficou|bem|muito) )*(?:justo|bom|otimo)"
    r"|(?:bem |muito )?justo(?: (?:o|esse|este) (?:preco|valor))?)\b(?! (?:seria|cobrar|vender|se|so|ou|mas|por|de|pra|para|menos|mais)\b)"
)
# "Acho um preço justo para o bolo de pote" praises the price of this dish. For anybody or anything else it is not cut.
# "Pode colocar o escondidinho no cardápio por esse preço": the whole clause, so nothing she adds goes unread.
_ON_THE_MENU = re.compile(
    r"((?:(?:ah|entao|sim|isso|claro|certo|beleza|moca) )*(?:(?:pode|quero)(?: ja)? (?:colocar|botar|por)|coloca|bota|poe) (?:(?:o|a|os|as|meu|minha|esse|essa|este|esta) )*(.+?) no (?:meu )?cardapio)"
    r"(?: (?:por|a|com) (?:ess[ea] (?:preco|valor)|r \d+(?: \d+)?))?(?: moca)?"
)
_FAIR_FOR = re.compile(
    r"(.*\bacho (?:\w+ ){0,5}?(?:justo|bom|otimo)(?: preco| valor)?) (?:para|pra|pro) ((?:(?:o|a|esse|essa|este|esta) )?)(.+)"
)
_THIS_DISH = {"prato", "receita", "de", "da", "do", "com", "e"}
# "Não quero trabalhar de graça" and "quero ver se a freguesia gosta" beside a yes are remarks. They must end the clause:
# "não quero perder dinheiro com esse prato" is about the dish. "Acho bom" counts when it is the whole clause. The reader still has the last word on them.
_A_LOSS = r"(?:(?:trabalhar|vender) de graca|perder dinheiro|(?:ter|tomar|levar|sair no|ficar no) prejuizo)"
_REMARK = re.compile(
    rf"\bnao quero {_A_LOSS}(?: (?:e )?nem {_A_LOSS})*$"
    r"|\b(?:quero|vou|vamos) ver se (?:(?:o|a|os|as|meus|minhas) )?(?:freguesia|fregues\w*|clientes?|clientela|povo|pessoal|vizinh\w+)"
    r" (?:vai |vao )?(?:gost\w+|compr\w+|aprov\w+)$"
    r"|^acho (?:muito )?(?:bom|otimo)$"
)
_NOT_JUST_A_REMARK = re.compile(r"\b(antes|primeiro|depois|mas|porem|so|ai|entao nao)\b")
_WHICH_PRICE = re.compile(r"\b(?:por|a) qual (?:(?:d\w+|\w+) ){0,2}?(?:precos?|valor(?:es)?)\b")
_BY_ITS_PLACE = re.compile(
    r"\b[oa] (?:de )?(?:mais barat[oa]|menor|maior|do meio)\b"
)  # "o mais barato, 14,90", and not "14,90 é barato"
_BECAUSE = re.compile(r"\b(porque|pois)\b.*")
_ANOTHER_WISH = re.compile(
    r"\b(outr[oa]s?|cancel\w+|tirar|pensar|explic\w+|esper\w+|car[oa]|decidir|antes|ruim|mas|porem|so que)\b|\bver\b.*\bprimeiro\b"
)
# With a short "pode", "ok" or "sim", every other word must be one of these or point to the dish.
_TO_BUY = re.compile(r"\b(compr\w+|mercado|busc\w+|trag\w+|peg\w+)\b")
_MONEY_WORDS = {"r", "reais", "centavos"}  # "R$ 17,90" reads as "r 17 90": a price beside her yes is not another wish
_WITH_A_YES = set(
    "sim pode ser isso claro certeza perfeito perfeita beleza blz ok okay bom boa otimo otima certo certinho show manda mande combinado fechado"
    " fechou partiu obrigada obrigado brigada legal ideia delicia maravilha tudo bem ta e por poe ponha coloca colocar bota botar pra dentro"
    " fico vai ser demorou concordo adoro amo gosto oba opa ah olha eba viu ne tranquilo gostei demais me te passa passar fecha faco senhora animada dona maria fia filha amiga meu minha nosso nossa".split()
)
# What may stand beside a price she takes. Narrower than small talk on purpose: "14,90 é pouco", "ver 14,90" and "14,90 amanhã" take nothing.
_BESIDE_A_PRICE = set(
    "a o de do da no na por pra para com e em sim pode ser isso claro certeza perfeito perfeita beleza blz ok okay bom boa otimo otima certo"
    " certinho show manda mande combinado fechado fechou fecha fechar partiu obrigada obrigado brigada legal ta poe ponha coloca colocar coloque"
    " bota botar bote anota anotar moca querida senhora minha filha viu ne ah oba opa eba entao eu quero queremos prefiro escolho aceito topo"
    " vou vamos vai fico vender esse essa este esta preco valor mesmo mesma cardapio la gostei adorei favor deixa deixar porcao prato receita ai meio".split()
)
_TOO_MUCH = re.compile(r"(?<!mais )(?<!bom )(?<!otimo )\b(car[oa]|carissim[oa]|demais|muito dinheiro)\b")
_NOT_TOO_MUCH = re.compile(r"\bnao (e|ta|esta|fica|ficou|acho|achei) (muito |tao )?car[oa]\b")
_SET_ASIDE = re.compile(
    r"(em vez d\w+( \w+)?|ao inv[ée]s d\w+( \w+)?|no lugar d\w+|\bdo que|\bmenos (que|de)|(?<=\d) a)\s+(os |as |o |a )?(R\$\s*)?\d+([.,]\d+)?",
    re.IGNORECASE,
)
_HYPOTHESIS = re.compile(r"\b(e se|se eu|quanto|sera que|talvez|nao sei)\b")
# "quero, se o Zé deixar", "quero, depois que consertar o forno": a yes that waits for something is not a yes yet.
_CONDITION = re.compile(
    r"\bse (?!deus quiser\b)(?:o|a|os|as|ele|ela|meu|minha|a gente|der|sobrar|couber|conseguir|tiver|puder|for|nao)\b"
    r"|\b(?:desde|contanto) que\b|\bse (?:eu|vc|voce|voces)\b|(?<!meu )(?<!nesse )(?<!no )(?<!em )\bcaso\b"
    r"|\b(?:depois|assim) que\b|\bquando (?:o|a|os|as|eu|ele|ela|meu|minha|tiver|sobrar|der|puder|consertar\w*|receber)\b"
)

_STILL_TO_ASK = re.compile(  # "quero, mas deixa eu falar com meu marido": somebody, or tomorrow, decides
    r"\bdeixa eu (so |primeiro )?(pensar|falar|perguntar|confirmar|conversar|ver com)\b"
    r"|\b(te )?(falo|confirmo|respondo|aviso) (amanha|depois|mais tarde)\b|\b(amanha|depois) (eu )?te (falo|confirmo|respondo|aviso)\b"
)

# What she has today: not what is gone, what she still has to buy, or what is somebody else's.
_GONE = re.compile(r"\b(tinha|tinhamos|tive|vendi|vendemos|doei|emprestei|roubaram|funcionava|dei (o|a|meu|minha|embora))\b")
_GOT_ANOTHER = re.compile(
    r"\b(tenho|temos|comprei)\b.*\b(nov[oa]|outr[oa])\b|\b(agora|hoje) (eu )?(tenho|comprei) (um |uma )?(nov[oa]|outr[oa])\b"
)
# "Consigo trocar o botijão", "posso comprar outro", "passo na revenda depois": what she will get is not what she has.
_GETTING = (  # "arrumar espaço" is making room, and buys nothing
    r"(?:trocar|comprar|buscar|pegar|arranjar|consertar|encomendar|pedir|arrumar(?! (?:um |uns |mais )?(?:espac|lugar)\w*))"
)
_WILL = r"(?:(?:consigo|conseguimos|posso|podemos|vou|vamos|pretendo|da (?:pra|para)|tenho como|temos como)(?: (?:sim|ate|ir|mandar|la|ja))*)"
_PLAN = re.compile(
    rf"\b(?:{_WILL} {_GETTING}"
    r"|(?:troco|trocamos|compro|compramos|busco|encomendo)(?=.*\b(?:hoje|amanha|depois|antes|logo|cedo|mais tarde)\b))\b(?P<what>.*)"
)
_GAS_PLAN = re.compile(  # with the gas, whoever swaps it and whenever: "meu marido troca", "já pedi", "chega amanhã"
    rf"\b(?:(?:{_WILL}|vai|vao) {_GETTING}|troco|trocamos|troca|compro|compramos|compra|busco|busca|traz|encomendo|arranjo|pego|peco"
    r"|pega(?= (?:o|um|outro)\b)|pedi|encomendei|chega(?= (?:hoje|amanha|depois|logo|ainda|na|no|segunda|terca|quarta|quinta|sexta)\b))\b(?P<what>.*)"
)
_PLAN_FILLER = set(
    "a o as os um uma outro outra novo nova ele ela isso esse essa de do da no na pra para sim moca querida ja la hoje amanha depois antes logo cedo"
    " tarde manha noite dia segundo mais agora rapido rapidinho facil tranquilo e que eu tambem segunda terca quarta quinta sexta feira sabado"
    " domingo semana vem revenda distribuidora cheio cheia".split()
)
_SHOP = r"(?:revenda|distribuidora(?! d[eo] (?!gas\b))|deposito d[eo] gas)"
_WHO_SELLS = rf"(?:(?:(?:moc[oa]|rapaz|homem|cara|pessoal|menin[oa]|entregador) d[aeo] )?(?:gas|{_SHOP})|dis[kq]\w* gas)"
_CALLED = r"(?:liguei|ligou|chamei|chamou|mandei|mandou)"
_GAS_SHOP = re.compile(  # going there or calling: "passo na revenda", "ligo pro gás", "chamo o moço do gás", "mando um zap pra revenda"
    rf"\b(?:(?:passo|passar|vou|ir|dou um pulo) (?:la )?(?:na|no|em) {_SHOP}"
    rf"|(?:lig(?:o|ar|a|amos|uei|ou)|mand(?:o|ar|a|amos|ei|ou) (?:um |uma )?(?:mensagem|zap|whats\w*|recado)) (?:la )?(?:pro|pra|para [oa]|na) {_WHO_SELLS}"
    rf"|cham(?:o|ar|a|amos|ei|ou) (?:la )?[oa] {_WHO_SELLS})\b"
)
# Gas for now and a refill for later: "dá sim, se acabar passo na revenda", "vou na revenda só mês que vem", "troco todo mês".
_JUST_IN_CASE = re.compile(
    r"\b(?:se|quando) (?:o gas |o botijao |um |ele |esse )?(?:acabar|acaba|acabe|precisar|precisa|faltar|falta)\b|\bqualquer coisa\b"
)
_AS_USUAL = re.compile(
    r"\b(?:sempre|tod[oa] (?:mes|semana)|(?:mes|semana) que vem|de \w+ em \w+ (?:mes|meses|semanas)|por mes|a cada)\b"
)
_ORDERED = re.compile(rf"\b(?:pedi|encomendei|{_CALLED})\b")
_THE_GAS = r"(?:gas|botijao|botija|bujao|cheio|cheia)"
_ANOTHER = rf"(?:outr[oa]|nov[oa])(?= ?$| (?:{_THE_GAS}|ontem|hoje|agora|ja)\b)"
_WHEN = r"(?:ontem|hoje|agora|ja|cedo|anteontem|na hora|rapid\w+)"
_DONE = (  # "comprei" and "recebi" are also for food and money, so they take nothing after them, or the gas
    rf"(?:comprei|recebi)(?= (?:{_WHEN}(?! (?:[oa]s?|uma?) )|(?:(?:[oa]|uma?|outr[oa]) )?(?:{_THE_GAS}|{_ANOTHER}))| ?$)"
)
# "Ele trocou na hora", "troquei de manhã": swapping and bringing are about the gas, unless another thing or a later day comes after.
_ANOTHER_THING = (
    rf"(?! (?:{_WHEN} )?(?:[oa]s?|uns|umas|uma?|outr[oa]|nov[oa]) "
    rf"(?!(?:(?:meu|minha) )?(?:{_THE_GAS}|{_ANOTHER}|vazi[oa])\b|(?:semana|mes|hora|dia) (?:atras|depois|passad[oa])))"
    r"(?! (?:mensagem|mensagens|ideia|zap|contato)\b)(?! de (?!manha|tarde|noite|novo)\w)"
    r"(?! (?:(?:so|para|pra|pro) )+(?:amanha|depois|segunda|terca|quarta|quinta|sexta|sabado|domingo)\b(?! nao\b))"
)
_THE_WRONG_ONE = rf"(?! (?:(?:[oa]|uma?) )?(?:{_THE_GAS} )?(?:errad|vazi)[oa])"
_SWAPPED = (
    re.compile(  # the empty one is what goes away in a swap: "trocou o botijão vazio"; "trouxe o vazio" is a wrong delivery
        rf"\b(?:(?:troquei|trocou|trocaram)\b|(?:trouxe|entregou|instalou|instalaram)\b{_THE_WRONG_ONE}){_ANOTHER_THING}"
    )
)
_DELIVERED = re.compile(
    rf"\b(?:{_DONE}|(?:chegou|trouxeram|veio|entregaram)(?! (?:(?:[oa]|uma?) )?(?:errad|vazi)[oa]| e volta)|instalei|ja colocaram(?! n[oa] (?:caminhao|rota|moto|carro))|(?:ta|esta) chei(?:nh)?o"
    r"|botij\w+ (?:ta|esta) cheia|(?:ta|esta) cheia [oa] botij\w+|(?:tenho|temos)(?: \w+)? reserva|(?:semana|mes) passad[oa])\b"
    r"|(?:^(?:sim |da sim )?e|\b(?:tenho|temos)) (?:um )?botij\w+ nov[oa]\b"
)
# "O frango chega amanhã", "me passa a lista que eu compro": what comes before the verb is not gas. It takes a sign of something else, because
# a word that is only unknown ("assim que eu receber eu compro") must not turn a plan into gas that she has.
_SOMEBODY_OR_SOMETHING = re.compile(  # "o João", "o frango"
    r"\b(?:o|a|os|as) (?!(?:gas|botijao|bujao|recarga|pedido|entrega|caminhao|dinheiro|novo|outro|gente|marido|filh[oa]|menin[oa]|moc[oa]|rapaz"
    r"|homem|cara|entregador|vizinh[oa]|revenda|distribuidora|segunda|terca|quarta|quinta|sexta|tarde|noite|minha|meu|seu|dona|que)\b)\w+"
)
# One test for "names a food", for the question and for the answer. The names that the pantry knows, and what is not in the spreadsheet.
_PANTRY_FOODS = {norm(name).split()[0] for item, names in pantry.ALIASES.items() for name in (item, *names)} - {
    "cheiro"
}  # "cheiro de gás"
_A_FOOD = (
    r"(?:requeijao|catupiry|milho|cenoura|coentro|cebolinha|pimentao|abobora|frango|mandioca|macaxeira|farinha|creme|ovo|manteiga|tomate|cebola|alho"
    r"|tempero|massa|molho|legume|verdura|linguica|calabresa|bacon|peixe|camarao|presunto|chocolate|cheiro verde|"
    + "|".join(sorted(_PANTRY_FOODS))
    + r")s?"
)
_SHOPPING = r"(?:lista|coisas|ingredientes?|compras|embalage\w+|marmitinhas|potinhos|potes)"
_TO_COOK_WITH = re.compile(
    rf"\b(?:{_A_FOOD}|{_SHOPPING}|resto|(?:o que|quanto|quantos|quantas) (?:(?:voce |for )?precis\w+|falta|de)|(?:me|so) (?:fala|diz)"
    r"|(?:super|hiper|mini)?mercado|mercadinho|mercearia|atacad\w+|feira|acougue|sacolao|padaria"
    r"|tudo(?: isso)?(?: eu)?$|^tudo (?:o )?meu \w+$|^tudo (?:a )?minha \w+$|tudo (?:o )?que (?:voce |for )?precis\w+"
    r"|(?:me (?:passa|manda)|pode (?:me )?(?:passar|mandar)) tudo)\b"
)
_AFTER_OR_FOR_SALE = re.compile(
    r"\b(?:depois d[aeo]s?|vendo(?: n[ao])?) \w+"
)  # "depois do mercado eu compro" does not say what she buys
# What she would buy or swap is a food: "comprar só o frango", "trocar o creme por requeijão". Not "trocar antes de cozinhar o frango".
_GETS_A_FOOD = re.compile(
    rf"^ ?(?:(?!(?:(?:outr[oa]|nov[oa])(?! {_A_FOOD}\b)|antes|depois|ate|para|pra|pro|com|sem|se|que|quando|enquanto|e|ou|ele|ela|isso|tempo|dia|cozinhar|fazer|assar)\b)\w+ )"
    rf"{{0,6}}(?:{_A_FOOD}|{_SHOPPING})\b"
)
_HER_PEOPLE = r"(?:seu|sua) (?:marido|filh[oa]|irma|irmao|mae|pai|vizinh[oa]|genro|nora|net[oa]|espos[oa]|sobrinh[oa]|cunhad[oa]|namorad[oa]|companheir[oa]|sogr[oa]|menin[oa]|ti[oa]|prim[oa]|amig[oa])"
_A_FOOD_FIRST = re.compile(
    rf"(?:e )*(?:(?:[oa]s? )?(?:{_A_FOOD}|{_SHOPPING})(?: d[eo] \w+)?|o (?:que (?:falta|faltar)|resto))(?: (?:voce|vc|a senhora|{_HER_PEOPLE}))?"
)  # "e o frango você consegue comprar amanhã?"
_FOOD_AND_THEN_YOU = re.compile(
    rf"\b(e (?:[oa]s? )?(?:{_A_FOOD}|{_SHOPPING})) e (?=(?:voce|vc|a senhora|{_HER_PEOPLE})\b)"
)  # "e o frango, você consegue comprar?"
_ONLY_A_NAME = re.compile(r"(?:[oa] )?\w+(?: d[eo] \w+)?(?: e)*")
_NOT_WHO = {"eu", "ele", "ela"}  # "o frango ele traz": somebody else is already the one who brings it
_ON_ITS_WAY = re.compile(r"\b(?:chega|vem|(?<!mercado )(?<!acougue )(?<!padaria )(?<!feira )entregam? (?:so )?amanha)\b")
_BRINGS = re.compile(r"(?:traz|troca|compra|busca|pega|vai)\b")
_FROM_THE_SHOP = re.compile(r"\bd[ao] (?:revenda|distribuidora|gas)\b")
_GAS_NOW = re.compile(
    r"\b(?:da(?! (?:(?:so )?(?:pra |para )?hoje|(?:pra|para) (?:trocar|comprar|buscar)))|(?:tenho|temos|tem)(?! (?:que|de|como|dinheiro|(?:so )?(?:pra |para )?hoje|(?:so )?um rest\w+)\b)|aguenta|chei[oa]|sobra"
    r"|troquei|trocamos ontem|comprei|chegou)\b"
)
# "Dá sim, não vou trocar o botijão agora": what she says no to is the swap.
_CLEARLY_HAS_GAS = re.compile(  # the whole clause, so that "tenho pra hoje" and "dá pra um dia" are not it
    r"(?:sim )?(?:(?:o gas |o botijao )?(?:da sim|da conta(?: sim)?|aguenta(?: sim)?|(?:ta|esta) cheio)|tenho gas sim)"
)
_NO_SWAP = re.compile(
    r"\bnao (?:vou|preciso|precisa|precisamos) (?:nem )?(?:trocar|comprar) (?:(?:o|um|outro) )?(?:botijao|gas)\b(?: (?:agora|hoje|ainda))?"
)
_BEYOND_TODAY = re.compile(r"\bmais (?:do )?que (?:so )?hoje\b|\b(?:dois|2) dias\b|\bsegundo dia\b")
_HAS_ONE = re.compile(r"\b(?:tenho|temos|tem|funciona\w*)\b(?! (?:que|de|como)\b)")  # "tenho sim, posso pegar ela"
_MENDS = re.compile(r"\b(?:trocar|arrumar|consertar|troco|trocamos)\b")  # but nobody mends what works
_THAT_SHE_WILL_GET = re.compile(
    rf"\bque (?:(?:voce|vc|a gente) )?(?:vai|for|vamos|precisa|quer) {_GETTING}\b"
)  # "o frango que você vai comprar"
_ASKS_TO_GET = re.compile(
    rf"\b(?:consegue|conseguiria|pode|poderia|precisa|precisaria|precisar|vai|quer|(?:tem|teria) (?:que|como)|da (?:pra|para)|tempo de)(?: \w+){{0,3}} {_GETTING}\b"
    rf"|\b(?:voce|a senhora|{_HER_PEOPLE}) (?:ja )?(?:troca|compra|busca|pega)\b(?: la\b)?"
)
# Where the object of "comprar" ends: "comprar | até as 18h", "comprar meio quilo | de frango", "trocar o botijão | com o dinheiro".
_OBJECT_ENDS = re.compile(
    r"\b(?:mais tarde|[an] tarde|[an] noite|ja|so|nos|nas|neste|nesta|dia|pelo|pela|sozinha|ate|antes|depois|hoje|amanha|ainda|logo|cedo|rapid\w*|agora|quando|se|com|sem|para|pra|pro|por|de|do|da|no|na|em|a tempo|nesse|nessa|essa"
    r"|esse|segunda|terca|quarta|quinta|sexta|sabado|domingo|e|ou)\b"
)
_THE_SAME = re.compile(
    r"\b(?:gas|botijao|bujao|cilindro|recarga|refil|outr[oa]|nov(?:inh)?[oa]|cheio|el[ea]|isso|algum|fiado|marido|filh[oa]|vizinh[oa])\b|^emprestado|^(?:mais )?uma?(?: (?:emprestad[oa]|p ?\d+|cheia))?$"
)
_MENDING = re.compile(r"\b(?:arrumar|consertar)$")
_SECOND_QUESTION = re.compile(
    r"\be (?=(?:sera que )?(?:(?:voce|vc|o que falta(?:r)?(?: (?:voce|vc|a senhora))?|(?:[oa]s?|seu|sua|esse|essa)(?: (?!(?:e|ou|que|se|amanha)\b)\w+){1,4}?(?: que (?:(?:voce|vc) )?tem(?: agora| ai)?)?) )?(?:consegue|conseguiria|pode|poderia|precisa|vai|quer|tem"
    r"|da(?! (?:esquina|rua|revenda|distribuidora|loja|vizinha|cozinha|casa|sua|minha)\b)|aguenta|funciona|ta|esta|troca|compra|busca|pega)\b)"
)
_ASKS_IF_SHE_HAS = re.compile(
    r"\b(?:da(?! (?:pra|para) (?:esperar|trocar|comprar|ser))|(?:tem|sobra)(?! (?:que|de|como)\b)|aguenta\w*|funciona\w*|chei[oa])\b"
)
_SAYS_SHE_HAS = re.compile(
    r"\b(?:da|tenho|temos|tem|aguenta\w*|funciona\w*|tranquil\w+|otim[oa]|bo[am]|chei[oa]|nov[oa]|sobra|certinh[oa]|troquei|comprei)\b"
)
_SAYS_SHE_CAN = re.compile(rf"\b(?:consigo|conseguimos|posso|podemos)\b(?! (?:cozinhar|fazer|usar|assar)\b)|\b{_GETTING}\b")
_HAS_IT = re.compile(r"\b(da conta|aguenta|chei[oa]|nov[oa]|sobra|troquei|comprei|tem bastante)\b")
_TO_GET = re.compile(r"\b(tenho|temos|preciso|precisamos|falta) (que |de )?(comprar|arrumar|consertar|trocar)\b")
_PEOPLE = r"(irma|irmao|vizinh[oa]|mae|sogra|nora|cunhada|comadre|tia|filh[oa]|amiga|prima)"
_GIVEN = re.compile(rf"\b(ganhei|comprei|peguei|herdei)( \w+)? d[ao]( minha| meu)? {_PEOPLE}\b")
_NOT_HERS = re.compile(
    rf"\bd[ao]( minha| meu)? {_PEOPLE}\b|\b(minha|meu|a|o) {_PEOPLE} (\w+ )?(tem|faz|fazia|fez|sabe|empresta)\b"
)
_SHORT_OF = re.compile(
    r"\b(pouc[oa]s?|pouquinh\w+|restinho|finzinho|finalzinho|so (pra|para) hoje|um de cada vez|um por vez|(no|na) final(?! de semana)"
    r"|tem (dia|hora|vez) que|vai embora)\b"
)
_ONE_AT_A_TIME = re.compile(r"\b(um aparelho|um|uma coisa) (por|de cada) vez\b")
_FAILED = re.compile(  # it was tried, and did not come out
    r"\b(empelotou|empelotava|desandou|talhou|grudou|queimou|deu errado|deu ruim|nao deu certo|ficou (horrivel|ruim|dur[oa]|encarocad\w+)"
    r"|virou (uma )?(cola|grude|papa|pedra)|(quis|quero|queria) (muito )?aprender)\b"
)
_HEARSAY = re.compile(r"\b(vi (na|no)|dizem|ouvi (dizer|falar)|na internet|me falaram)\b")
_OWN = re.compile(r"\b(faco|fiz|sei|consigo|aprendi|eu)\b")
_LATER = re.compile(  # she has not decided yet
    r"\bte (falo|confirmo|aviso|respondo|digo)\b|\b(deixa eu|vou|preciso|tenho que) (pensar|falar|confirmar|perguntar|conversar|pedir|ver com)\b"
    r"|\bano que vem\b|\bum dia (eu )?(faco|vejo|quero|vou)\b|\bdepois (eu )?(vejo|decido|falo|confirmo)\b"
)
# She hears of a price, not chooses one: somebody else's, an old one, or one she is still weighing.
_THEIR_PRICE = re.compile(r"\b(cobra|cobram|vendem|vizinh[oa] vende|vendia|vendi|cobrava|ano passado)\b")
# "Depois eu vejo a conta da embalagem e do gás com você": all the words such a sentence may have. A price, "isso", "antes" or "mas" is not one of them.
_OTHER_COST = re.compile(r"\b(embalage(m|ns)|marmitas?|gas|luz|energia)\b")
_LOOKS_LATER = re.compile(r"\b(vou (ver|olhar)|vejo|olho)\b")
_NOT_NOW = re.compile(
    r"\b(depois|pra nao ficar no prejuizo|para nao ficar no prejuizo)\b"
)  # "vou ver a conta do gás" may come before the price
_CALM_DOWN = re.compile(r"(?<!\bcom )\bcalma\b")  # "calma, vou ver" asks to wait; "depois eu vejo com calma" does not
_IN_A_LOOK = set(
    "a o as os da do das dos de e ah eu ai tambem so depois vou ver vejo olhar olho aqui conta contas custo custos com calma voce"
    " moca minha filha pra para nao ficar no prejuizo embalagem embalagens marmita marmitas gas luz energia".split()
)
_WEIGHING = re.compile(
    r"\b(entre|pensar|decido|decidir|deixa eu ver|vou ver|puxad[oa]|primeiro (eu )?(quero )?(entender|ver|saber|pensar))\b"
)
_TWO_PRICES = re.compile(r"\d\s*ou\s*(?:R\$\s*)?\d|\d,\d\d\s*e\s*(?:R\$\s*)?\d+,\d\d", re.IGNORECASE)
_COUNTED = r"\s*(marmit|porc|porç|unidad|pessoa|client|quentinha|pote)"
_OLD_PRICE = re.compile(r"\b(era|eram|custava|estava|tava)\s+(?:uns |por |a )?(?:R\$\s*)?\d+(?:[.,]\d+)?", re.IGNORECASE)
_IF_FOUND = re.compile(r"\bse (eu )?(achar|tiver|encontrar)\b")
_GUESS = re.compile(r"\b(nao sei|sei la|sera que|nao tenho certeza|chuto)\b")  # "acho que é uns 7,50" is how she quotes a price
_IF_NEEDED = re.compile(r"\bse (for preciso|precisar)\b")  # a plan B of hers, and not a condition
_CHOOSES = re.compile(r"\b(coloca|poe|bota|fico com (esse|este)|esse mesmo|vai ser (esse|este))\b|^(sim )?demorou$")

_JOINTS = re.compile(r",(?!\d)|(?<!\d),|[:()—]| - |(?=\b(?:mas|por[ée]m|s[óo] que|embora|apesar)\b)", re.IGNORECASE)
_SENTENCES = re.compile(r"(.+?)([!?;\n…]+|\.(?!\d)|$)", re.DOTALL)
# "Deu certo, e agora?": she tells first and then asks what comes next, so the question is a sentence of its own.
_THEN_WHAT = re.compile(r",?\s+(?=(?:e agora|e a[ií]|o que (?:eu )?fa[çc]o agora)\s*\?)", re.IGNORECASE)
_LEADING_PRICE = re.compile(r"^\W*(?:op[cç][aã]o \w+\W*|\d+[.)]\s*)?(?=R\$)", re.IGNORECASE)
_AN_AMOUNT = re.compile(r"R\$\s*\d+(?:\.\d{3})*(?:,\d{1,2})?|\d+,\d{2}(?!\d)")
_NOT_THE_PRICE = re.compile(  # the words before an amount that is profit, fee or cost
    r"\b(lucr\w+|sobr\w+|receb\w+|ganh\w+|cust\w+|gast\w+|tir\w+|taxa|fica|ficam|abaixo|minimo|ingredientes?|compras?|embalage(m|ns)|gas|luz|energia)\b"
)
_SELLS_FOR = re.compile(r"\b(vend\w+|cobr\w+|preco) (a|por|de)$")
_OF_PROFIT = re.compile(
    r"(de|do|da|no|pra|para) (?:(?:o|a) )?(?:seu |sua )?(lucro|taxa|custo|ingredientes?|bolso|voce(?! (?!(?:\w+ )?(?:guardar|investir|reinvestir|gastar|juntar|poupar|ficar|receber)\b)(?:\w+ )?\w+[aei]r\b))\b"
)
_IS_PROFIT = re.compile(  # right before an amount: "você lucra R$ 4,11", "lucro de R$ 4,11", "R$ 14,90 dá R$ 4,11"
    r"\b(?:(?:lucr\w+|sobr\w+|receb\w+|ganh\w+|cust\w+|gast\w+|taxa|ingredientes?)(?: (?:e|sao|seria|de|da|por porcao|voce|so))*"
    r"|tir\w+(?: (?:os|as))?|abaixo de)$"
)
_A_COST = r"(?:[oa]s? )?(?:ingredientes?|taxa(?: do ifood)?|gas|luz|energia|embalage(?:m|ns)|custos?|compras?)"
_WITH_A_COST = re.compile(r"\b(?:descontando|ingredientes?|gas|luz|energia|embalage\w+|custos?|compras?)\b")
_FEE_INSIDE = re.compile(  # "já com a taxa, R$ 14,90". "Com os ingredientes, R$ 9,30" is what she spends
    rf"\b(?:(?:contando|incluindo|considerando|pagando|descontando)(?: ja)? {_A_COST}(?: (?:e )?{_A_COST})*"
    r"|com(?: ja)?(?: os ingredientes e)? a taxa(?: do ifood)?)$"
)
_COSTS = re.compile(r"\bcust\w+$")  # "para o cliente a marmita custaria R$ 14,90"
_WOULD_COST = re.compile(r"\bcustari\w+$")  # "o escondidinho custaria R$ 14,90" proposes a price
_FOR_THE_BUYER = re.compile(r"\b(?:para|pra|pro) (?:o |a )?(?:cliente|quem)\b")
_WHO_BUYS = re.compile(r"\b(clientes?|quem (compra|pede|come))\b")
_HER_COST = re.compile(
    r"\b(ingredientes?|taxa|(?<!quem )compras?|gas|luz|energia|embalage\w+|voce|te|lhe|porcao|porcoes|fazer|preparar|produzir|vend\w+)\b"
)
_A_PORTION = re.compile(r"\bporc(?:ao|oes)\b")
_NEW_CLAUSE = re.compile(r"[,;:.]|\be\b|\bmas\b")
_MORE_OR_LESS_PROFIT = re.compile(r"\b(?:mais|menos|maior|menor) (?:lucro|sobra|ganho)$")
_WHAT_IT_LEAVES = re.compile(r"\s*(?:deixa|dá|rende|sobra|tem)\b", re.IGNORECASE)  # "… mais lucro, R$ 14,90 deixa menos"
_LOWERED = re.compile(r"(?<!\bpreco )(?<!\bpartir )\bde$")  # "de R$ 20,90 → R$ 17,90": the old price and the new one
_ON_WHICH_OCCASION = re.compile(  # "R$ 14,90 se for no almoço"
    r"\s*(?:se\b|quando\b|(?:n[oa]|(?:para|pra) [oa]) (?:almoço|jantar|semana|fim|estreia|promoção|começo|início)\b)",
    re.IGNORECASE,
)
_CALLED_THE_PRICE = re.compile(  # "o preço do prato seria R$ 14,90"
    r"\bpreço(?! m[ií]nimo)(?:\s+(?:d[oa]|de|final|sugerido|seria|é|fica(?:ria)?|sai|\w+(?=\s+(?:seria|é|fica))))*\s*:?\s*(R\$\s*\d+(?:,\d{2})?)",
    re.IGNORECASE,
)
_SUGGESTS = re.compile(r"\b(que tal|sugiro|sugeriria|recomendo|iria de)$")
_LEAVES_HER = re.compile(r"(?:voce |te )?(?:fica|ficam)(?: com)?")  # "com R$ 17,90, fica R$ 6,81"
_POINTS_TO = re.compile(r"\s*(?:→|[-=]>|[=:–—-])\s*")  # "- R$ 14,90 → R$ 4,11"
_GIVES = re.compile(r"\b(da|dao|vao|deix\w+|rend\w+)$")  # "R$ 14,90 dá R$ 4,11": a profit only beside the price that gives it
_IT_GIVES = re.compile(r"\W*(dá|dão)\b", re.IGNORECASE)  # "dá lucro", and not "da taxa": norm() takes the accent away
_PROFIT_COLUMN = re.compile(r"\b(lucr\w*|sobr\w*|receb\w*|ganh\w*|taxa|cust\w*|ingredientes?|bolso)\b")
_COMPARED = re.compile(r"\b(mais|menos|maior|menor|melhor|bom|alto|baixo)\b")  # "Mais lucro" names an option, not the profit
_PRICE_COLUMN = re.compile(r"\b(preco|vend\w*|cobr\w*)\b")
_FROM_TO = re.compile(r"\b(\d+) ?(?:h|horas)? (as|ate|a|e) (\d+) ?(?:h|horas)\b")
_TIME_OF_DAY = re.compile(r"\b\d+ ?(h|horas) da (manha|tarde|noite)\b")
_HOURS = re.compile(r"\b\d*\s*(h|hora|horas)\b|\d+h\d*", re.IGNORECASE)

# A number in "uso 3 bocas" or "leva 90 minutos" describes the dish. In "tenho 4 bocas" it describes her kitchen.
_DISH_VERBS = set(
    "uso usa usam usando leva levo levam levando demora demoro demoram rende vai vao gasta gasto precisa preciso ocupa pede fica ficam"
    " deixo asso faco sai saem".split()
)
_HER_VERBS = set(
    "tenho temos tem funciona funcionam funcionando posso consigo sobra sobram livre livres disponivel disponiveis".split()
)
_THE_RECIPE = set("leva levam demora demoram rende gasta pede ocupa sai saem".split())  # never her limit, even after the question
# The only words allowed between "tenho" and the number when nobody asked. "Tenho uma receita de 90 minutos" has another one.
_ABOUT_THE_KITCHEN = set(
    "a o as os um uma uns umas de do da das dos no na nos nas com e ou ate so somente apenas mais menos que cerca quase maximo minimo meu minha"
    " nosso nossa num numa aqui la casa hoje eu ja sim sempre ai entao olha oi ola sao ser tempo fogao cooktop gas eletrico inducao novo velho bom grande"
    " pequeno boca bocas queimador queimadores usar cozinhar trabalhar mexer ficar contar livre livres disponivel h hora horas min minuto minutos"
    " seguida seguidas direto normal tarde manha noite dia semana sabado domingo vez cada todo toda por pra para meio meia".split()
)
_ABOUT_HOW_LONG = set("volta torno coisa perto media periodo".split())  # "por volta de 2 horas", only as an answer
_OF_THE_DISH = re.compile(
    r"\b(minutos|horas?|h|min) (de|no|ao|em) (forno|fogo|fogao|cozimento|preparo|panela)\b|\bate ficar\b|\bentao\b.*\bcabem?\b|\b(e|eh) o que leva\b|\bta pronto\b"
)
_ASKS_LIMIT = re.compile(
    r"\b(tem|pode|podem|consegue|funciona\w*|acendem?|livres?|disponive\w+|sobra|costuma ter|de cada vez|de uma vez|por vez|por dia|quanto tempo voce|ao mesmo tempo|juntas|quantos minutos)\b"
)
_ASKS_DISH = re.compile(r"\b(receita|prato|leva|levam|demora|rende|porcoes|usa)\b")
_WORKING = re.compile(
    r"\b(funcion\w+|livres?|prest\w+|pegam?|acendem?|(so )?uso|posso usar|cabem|so da|so posso|(?<!nao da pra )(?<!nao da para )(?<!nao posso )contar com|boas?|bons)\b"
)
_THEY_WORK = re.compile(  # "as 4 bocas funcionam", "só uma boca do fogão tá funcionando"
    r"\b(?:as |os |so |apenas )?\w+ (?:bocas?|queimador(?:es)?) (?:d[oe] (?:meu )?fogao )?(?:todas |todos )?(?:ta |tao |esta |estao )?"
    r"(?:funciona(?:m|ndo)?|acendem?|prestam?|pegam?)\b"
)
_PER_SESSION = re.compile(  # "cozinho 2 horas por vez", with nothing cooked in it: "cozinho o frango 2 horas" is the dish
    r"(?:e |eu |ai |sempre |normalmente |geralmente )*cozinho (?:por |ate |umas? |uns )*(?:\d+|uma|duas|tres|quatro|cinco)(?: e meia)? ?(?:h|horas?|min|minutos)(?: e meia)?"
    r" (?:por vez|de cada vez|cada vez|de uma vez|seguid[oa]s|por dia)"
)
_WHOLE_STOVE = re.compile(  # "as duas bocas eu consigo usar, o fogão tem 4 e todas funcionam": the two asked about are no limit
    r"(?:sim )?(?:(?:eu )?(?:consigo|posso) usar as \w+ bocas|as \w+ bocas (?:eu )?(?:consigo|posso) usar)(?: sim| juntas| ao mesmo tempo| do fogao)*"
    r" (?:e )?(?:o |meu |o meu )?fogao tem \w+ bocas (?:e )?todas (?:elas )?(?:funcionam|estao funcionando)(?: bem| direitinho| sim)?"
)
_NOT_ALL = re.compile(r"\bnem tod[oa]s\b")
_ALREADY_THE_REST = re.compile(
    r"\bso (?:tenho |tem |uso )?(?:\d|uma?|duas|tres|quatro|cinco)|\bfuncionando\b"
)  # "só 3, uma queimou"
_FAULT = re.compile(r"\bnao (funcion\w+|prest\w+|pegam?|acendem?|ta|esta|estao)\b")
_POORLY = re.compile(  # it works, but not well enough to count on
    r"\b(entupid[oa]s?|ruim|ruins|pessim[oa]s?|fra(c|qu)\w+|falha(m|ndo)?|problem\w+|precis\w+ (de )?(um )?(consert\w+|arrum\w+|ajeit\w+)|as vezes|de vez em quando|(pra|para) (consertar|arrumar)|apaga\w*|vaza\w*|deslig\w+|falh(ou|ava)|queima(m|va|vam)?|cru[as]?)\b"
)
_ONE_OF_THEM = re.compile(  # "uma não dá chama": after the number of burners, one told apart has something wrong
    r"^(?:mas |so que |porem |e |ai |tem )*(?:(?:uma|duas|tres|\d)\b|(?:a|as) outras?\b)(?! (?:botij|panela|grande|pequen|medi|maravilha|beleza|delicia))"
)
_JOINED_FAULT = re.compile(  # "4 bocas e uma é fraquinha"
    r"\b(?:bocas|queimadores) e ((?:uma|duas|tres|\d) (?:e|ta|tao|esta|estao|nao|so|com|sem|vive|sempre|solta|demora|falha|apaga)\b)"
)
# The whole "mas" must be made of these: "tenho, mas é pequeno" is still an oven, "mas é velho e queima tudo" is not.
_PLAIN_BUT = set(
    "mas so que porem embora apesar e ele ela eles elas esta ta bem muito meio um pequeno pequena pequenininho velho velha velhinho antigo antiga"
    " simples modesto novo nova bom boa otimo otima limpo limpa funciona funcionam funcionando da conta certo direito direitinho certinho normal"
    " normalmente ainda sim aguenta aguentam tranquilo moca forno todas todos sempre uso".split()
)
_HOW_OFTEN = re.compile(  # "às vezes faço bolo" is use, "às vezes funciona" is a fault
    r"\b(as vezes|de vez em quando) (eu )?(faco|uso|asso|cozinho|fazemos|usamos)\b|\b(faco|uso|asso|cozinho) (as vezes|de vez em quando)\b"
)
_ONLY_PARTLY = re.compile(r"\b(so(?! que)|pouc[oa]|tem que|tem dia|tenho que)\b")
_ANOTHER_MATTER = re.compile(
    r"\b(nao vou usar|me (diz|fala|passa|manda|conta)|quanto|qual|preco|mercado|lista|caixa|fila|pressa)\b"
)
_ALL_WORK = re.compile(r"\btodas (elas )?(funcionam|acendem|prestam|pegam)\b")
_FOR_ONE_DISH = re.compile(  # "mas uso só uma para essa panela" is what the dish takes, not what the stove has
    r"(?:mas |so que |porem )?(?:eu )?(?:so )?(?:uso|vou usar|preciso de) (?:so |apenas )?\w+ (?:bocas? )?"
    r"(?:(?:para|pra|com) (?:essa|esse|esta|este)|nessa|nesse|nesta|neste) (?:panela|receita|prato|comida)"
)
_ALL_AT_ONCE = re.compile(  # she says in so many words how many burners she can use at the same time
    r"(?:(?:e|sim|claro) )*(?:eu )?(?:posso|consigo|da para|da pra) (?:deixar|usar|acender|ligar) (?:as )?(?:\d|duas|tres|quatro) "
    r"(?:bocas )?(?:acesas |ligadas )?(?:ao mesmo tempo|juntas)"
)
_MAY_TAKE_IT_BACK = re.compile(
    r"\b(?:\d+|uma|duas|tres|quatro|nao|so|bocas?|fogao|gas|acend\w*|funciona\w*|todas|juntas|outras?|mais|menos"
    r"|nem|metade)\b"
)
_DOUBTS_IT = re.compile(r"\b(acho|sera|sei)\b")
_ABOUT_SELLING = re.compile(  # "será que vende bem?" doubts the sale, and not the stove
    r"\b(vend\w+|compr\w+|preco|cobr\w+|cust\w+|lucr\w+|car[oa]s?|barat\w+|client\w+|vizinh\w+|pessoal|povo|gost\w+|receita|sabor|entreg\w+"
    r"|sucesso|fica\w* (?:bo[am]s?|gostos\w+))\b"
)
_JUST_TALKING = re.compile(r"(?:ai |ah |bom )?sei la")  # "sei lá, será que vende?": the doubt is what comes next
_ABOUT_BURNERS = re.compile(r"\b(bocas?|queimador(?:es)?|fogao|acend\w*|(?:d[ae]|as) (?:frente|tras)|(?:as|a) outras?)\b")
_WORK = r"(?:funciona\w*|acend\w*|peg(?:a|am|ando)|prest(?:a|am)|lig(?:a|am)|dao chama|(?:es)?ta[om]? (?:boas?|livres?))"
_SIZE = r"(?:grandes?|pequenas?|maior(?:es)?|menor(?:es)?|medias?|rapidas?)"
_FEWER_WORK = re.compile(  # how many burners she has or can use, and not "uso 2 bocas no arroz", one dish of hers
    r"\b(?:(?<!receita )(?<!prato )(?:so|apenas|somente|no maximo) (?:\w+ ){0,4}?(?P<only>\d+|uma|duas|tres)\b"
    rf"(?! (?!bocas?|queimador|boas?|{_WORK}|por vez|de cada vez|ao mesmo|juntas|delas)\w)"
    r"|(?:tenho|tem|sao|com|de) (?P<has>\d+|uma|duas|tres) (?:bocas?|queimador(?:es)?)\b"
    rf"(?: {_SIZE} e (?P<more>\d+|uma|duas|tres) (?:bocas? )?{_SIZE}\b)?"
    rf"|(?P<work>\d+|uma|duas|tres) (?:bocas? )?(?:so )?(?:{_WORK}|por vez|de cada vez))"
)
_THE_DISH_TAKES = re.compile(  # "a panqueca só precisa de 2", "pra panqueca só uso 2": not a word about the stove
    r"(?:mas |e |ai )?(?:(?:a|o|essa|esse|esta|este) (?!boca|fogao|gas|queimador)\w+(?: d[aeo] \w+)? (?:so|apenas) (?:usa|precisa|gasta|ocupa|leva|pede)\b.*"
    r"|(?:pra|para) (?:a |o |essa |esse )?(?!mim|cozinhar|usar|tudo|todas?|todos?|trabalhar|acender|ligar)\w+ (?:eu )?(?:so|apenas) (?:uso|vou usar|preciso)\b.*)"
)
_ONE_PART_ONLY = re.compile(
    r"\b(?:so|apenas|somente) (?:\w+ ){0,3}?(?:(?:as|a|na|nas|da|das) (?:d[ae] )?(?:frente|tras|esquerda|direita)|metade(?! d[aeo]s? (?!bocas|fogao|queimador)))\b"
)
_SOME_DO_NOT = re.compile(  # "duas não pegam", "uma queimou", "as de trás nem ligam", "tá com duas ruins"
    r"^(?:(?:mas|so que|porem|e|ai|que|tem|tenho|ta|esta|com) )*(?:\d|uma|duas|tres|metade|nem todas"
    r"|(?:a|as) (?:(?:bocas?|queimador(?:es)?) )?(?:outras?|d[aeo] tras|da frente))\b"
    r"(?: (?:bocas?|queimador(?:es)?|delas|das (?:quatro|4|bocas|outras)|d[aeo] (?:tras|frente|fogao|meu)|fogao|ja|ainda|tambem"
    r"|quase|sempre|eu|ate|que|hoje|agora|grandes?|pequenas?|esta|estao|ta|tao|foi|ficou|com|meio))* "
    rf"(?:(?:nao|nem|nunca) (?:\w+ )?{_WORK}|par(?:ou|aram)|entupi\w+|ruim|ruins|problemas?|defeitos?|queimou|queimaram"
    r"|quebrou|quebraram|quebradas?|queimadas?|pifou|pifaram|estragou|estragaram|estragadas?)\b"
    r"|^nem todas\b(?! as (?!bocas|quatro|4)| \w+ (?:eu |ela )?(?:gost|fac|vend))"
)
_NOT_ALL_BURNERS = re.compile(
    rf"\bnao (?!vou usar)(?:\w+ ){{0,3}}?(?:(?:todas|as) .*|{_WORK}|(?:posso|consigo|da para|da pra) (?:usar|acender|ligar).*)$"
)
_THE_DISH_FITS = re.compile(  # "então as 2 da panqueca não são problema": what the dish takes, beside the number above
    r"(?:entao|e|ai|dai) as (?:\d|uma|duas|tres|quatro) (?:bocas )?(?:da|do|dessa|desse|para a|para o|pra) \w+"
    r" (?:nao sao (?:um )?problemas?(?: nenhum| algum)?|cabem)(?: tranquilo| direitinho| sim| bem| folgado)?"
)
_SHE_DENIES_A_FAULT = re.compile(
    r"\bnao sao (?:um )?problemas?\b|\b(?:nao tenho|nunca (?:tive|deu|deram)) (?:nenhum )?problemas?\b"
    r"|\bnunca (?:quebr|queim|estrag|pif|falh)\w+\b"
)
_THE_OTHERS = re.compile(r"\b(outras?|resto|demais)\b")  # "... as outras estão ocupadas" is about the stove after all
_DOUBTS_THE_COOKING = (
    re.compile(  # "mas parar e religar a carne eu não sei se dá certo": stopping a food midway, and nothing about the stove
        r"(?:mas |so que |porem )(?:parar|religar|congelar|guardar)(?: e (?:parar|religar|congelar|guardar))?"
        r" (?:(?:a|o|as|os|essa|esse) )?(?:carne|frango|feijao|arroz|massa|molho|peixe|carne moida|comida)"
        r"(?: eu)? nao sei se (?:da|fica|vai dar) (?:certo|bom|boa)"
    )
)
_TOMORROW = re.compile(r"\b(amanha|outro dia|semana que vem|depois eu)\b")
_BUT = ("mas ", "so que ", "porem ", "embora ", "apesar ")
_SOMEBODY_ELSES = re.compile(
    r"\b(irma|irmao|vizinh[oa]|mae|sogra|nora|cunhada|comadre|tia|filh[oa]|amiga|antig[oa]|tinha|tive|ganhar|vi|quero|queria|comprar|ideal)\b"
)
_CORRECTS = re.compile(r"\b(falei errado|errei|me enganei|na verdade|me confundi)\b")
_AFTER_A_BARE_NUMBER = set(
    "a ao as boas bons cada da das de delas e em esta estao funciona funcionam funcionando livre livres mais mesmo na nao no o ou para por"
    " pra prestam pegam acendem sem queimada queimadas quebrada quebradas queimou quebrou sim so ta".split()
)

_COMMON = set("fazer faco para minha pode voce senho funci tenho recei prato quero essa esse assim".split())

# "Quantas bocas?" is answered by "uma", "duas" or a digit. "Um" is the oven: nobody says "um boca".
_A_COUNT = re.compile(r"\b(?:\d+|uma(?! (?:maravilha|beleza|delicia|vez)\b)|dois|duas|tres|quatro|cinco|seis)\b")
_THE_OVEN_ONE = re.compile(
    r"(?:\b(?:tenho|tem)(?: so| apenas| sim)*|^(?:so |apenas )?)\s*\bum\b(?! (?:pouco|monte|bocado|queimador|bico|fogao)\b)"
)
_YES_BY_ITSELF = re.compile(
    r"(?:claro|isso|sim|tenho|tem|(?:e |ta |esta )?(?:funciona|funcionando|novo|novinho|nova|novinha|otimo|otima))"
    r"(?: (?:sim|e|muito|bem|direitinho|certinho|otimo|que|funciona|funcionando|novo|novinho))*"
)
# "Tem panela de pressão? Quantas bocas?": "tenho uma" is the pan, "tenho uma que acende" is the burner, "tenho só uma" is either.
_FEMININE_TOOLS = ("air_fryer", "panela_de_pressao", "batedeira", "churrasqueira")
_THE_TOOL_ONE = re.compile(r"\b(?:tenho|tem)(?: sim)* uma\b(?! (?:que|bocas?|maravilha|beleza|delicia|vez)\b)")
_ONE = re.compile(r"\buma\b")
_THAT_LIGHTS = re.compile(  # "4 que acendem", and not "4 que acendem mal" or "4 que acendiam"
    r"\b(?:\d+|[a-z]+) que (?:acendem?|pegam?)(?: (?:muito|bem|direitinho|certinho|normal|normalmente|sim))*$"
)
_EITHER_ONE = re.compile(
    r"\b(?:tenho|tem) (?:so|apenas) uma\b(?! boca)|\b(?:so|apenas) (?:tenho|tem) uma\b(?! boca)|\b(?:tenho|tem) uma (?:so|apenas)\b(?! boca)|\buma que (?!acend|peg)"
)
_HOW_MANY_BURNERS = re.compile(r"\bquant[ao]s\b.*\bbocas?\b|\bbocas?\b.*\bquant[ao]s\b|\bquantas (acend|funcion|peg)\w+")
_WORDS = {
    **{"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8, "nove": 9},
    **{"dez": 10, "onze": 11, "doze": 12, "treze": 13, "quatorze": 14, "catorze": 14, "quinze": 15, "dezesseis": 16},
    **{"dezessete": 17, "dezoito": 18, "dezenove": 19, "vinte": 20, "trinta": 30, "quarenta": 40, "cinquenta": 50},
    **{"sessenta": 60, "setenta": 70, "oitenta": 80, "noventa": 90, "cem": 100, "cento": 100, "duzentos": 200, "trezentos": 300},
    **{"quatrocentos": 400, "quinhentos": 500, "seiscentos": 600, "setecentos": 700, "oitocentos": 800, "novecentos": 900},
}
NUMBER_WORDS = tuple(_WORDS)


@dataclass(frozen=True)
class Heard:
    """The message of hers that holds a quote, what the agent had just written, and what she wrote afterwards."""

    session: str
    index: int
    quote: str
    message: str
    asked: str = ""
    later: tuple[str, ...] = ()


@dataclass(frozen=True)
class Refusal:
    """Why a quote proves nothing.

    ``soft`` marks the three refusals where the rules did find her answer and stumbled on something else beside it: words
    that are not part of a yes (unknown ones, her routine, praise for the price), what looks like a catch, or something
    she said about the stove just before the number of burners.
    A second reading may lift those. It can never make up a yes.
    """

    problem: str
    fix: str
    soft: bool = False
    short: bool = False  # for a lifted confirmation: the answer named no subject


@dataclass(frozen=True)
class _Clause:
    raw: str
    words: str
    sentence: int
    question: bool


@dataclass(frozen=True)
class Figure:
    """A number of hers with the word it counts: 4 "bocas", 1.5 "hora". ``verb`` tells whose number it is."""

    value: Decimal
    unit: str
    verb: str = ""
    before: tuple[str, ...] = ()  # the words of the clause that come before the number


def confirms(heard: Heard, subject: Subject, status: str, value: int | None = None) -> Refusal | bool:
    """Why the quote does not prove the fact. When it does: True for a short answer that names no subject, else False."""
    clauses = _clauses(heard.message)
    short = False
    cautious: Refusal | None = None
    for first, last in _places(clauses, heard.quote):
        touched, sentence, after = _around(clauses, first, last)
        if not _names(subject, clauses, first, last, sentence):
            if any(catalog.mentioned(c.words) - {subject.key} for c in touched) or not subject.in_question(norm(heard.asked)):
                return Refusal(
                    f"essas palavras não falam de {subject.label}, e a sua última mensagem não perguntou isso",
                    f"pergunte a ela sobre {subject.label} e guarde a resposta",
                )
            if subject.key in ("gas", "energia") and any(
                re.search(r"\b((?<!de )sobra\w*|cabe\w*|lugar\w*|espac\w*|vazi[oa])\b", c.words) for c in touched
            ):
                return Refusal(f"isso fala de espaço, e não de {subject.label}", f"pergunte de novo só sobre {subject.label}")
            short = True
        if short and status == "yes" and not subject.has_number and not subject.technique:
            if _counts_the_burners(sentence, heard.asked, subject.key in _FEMININE_TOOLS):
                return Refusal("esse número responde sobre as bocas do fogão", f"pergunte só sobre {subject.label}")
            if plan := _yes_to_getting(subject, heard.asked, " ".join(c.words for c in sentence)):
                return plan
        if short and status == "yes" and subject.key == "bocas" and _answers_the_oven(sentence, heard.asked):
            return Refusal("isso responde sobre o equipamento, e não sobre as bocas", "pergunte só quantas bocas ela pode usar")
        if status == "no":
            said = _told(touched)
            harmless = _NEGATION.search(said) and not _negative(said) and not _broken(said) and not _poorly(said)
            if harmless or (_only_asks(touched, sentence) and not _negative(said) and not _broken(said)):
                return Refusal("essas palavras não dizem que ela não tem", f"pergunte de novo sobre {subject.label}")
            continue
        refusal = (
            _limit(heard, subject, value, touched, sentence, after)
            if subject.has_number
            else _affirmed(subject, clauses, first, touched, sentence, after, heard.asked)
        )
        if refusal and not refusal.soft:
            return refusal
        cautious = cautious or refusal
    if status == "yes" and (denial := _denied_later(heard, clauses, subject, value)):
        return Refusal(f"depois disso ela disse “{denial}”", "vale a última palavra dela; pergunte de novo se ficou dúvida")
    return replace(cautious, short=short) if cautious else short


def works_for_her(heard: Heard, subject: Subject, note: str) -> Refusal | None:
    """A workaround needs her saying that this one works. Her question, or the sentence that reports the problem, does not count."""
    way = _stems(note)
    clauses = _clauses(heard.message)
    fix = "proponha a adaptação e guarde a resposta dela, se ela disser que funciona"
    for first, last in _places(clauses, heard.quote):
        touched, sentence, _ = _around(clauses, first, last)
        text = _told(touched)
        if _negative(_WITHOUT.sub(" ", _HARMLESS.sub(" ", text))) or _broken(text):
            return Refusal("essas palavras contam o problema, não uma solução", fix)
        if _UNSURE.search(text):
            return Refusal("ela não deu certeza de que funciona", fix)
        if _only_asks(touched, sentence):
            return Refusal("isso é uma pergunta dela, não uma resposta", fix)
        if re.search(r"\b(outr[oa]s?|trocar|mudar|ver|ruim)\b", " ".join(c.words for c in sentence)):
            return Refusal("ela não disse que faz desse jeito", fix)
        whole = " ".join(c.words for c in sentence)
        if _CONDITION.search(_IF_NEEDED.sub(" ", whole)) or _LATER.search(" ".join(c.words for c in clauses)):
            return Refusal("isso ainda depende de alguma coisa", "resolva o que falta com ela e pergunte de novo")
        if _FAILED.search(_HARMLESS.sub(" ", whole)):
            return Refusal("essas palavras contam o problema, não uma solução", fix)
        if _HEARSAY.search(whole) or (
            _NOT_HERS.search(whole) and re.search(r"\b(fazia|faz|fez)\b", whole) and not _OWN.search(whole)
        ):
            return Refusal("ela contou o que outra pessoa faz, não que ela faz", fix)
        if re.search(r"\bhoje\b", norm(note)) and _TOMORROW.search(whole) and "hoje" not in whole.split():
            return Refusal("ela não disse que faz hoje", fix)
        answered = way & _stems(heard.asked) and (way & _stems(text) or not any(catalog.mentioned(c.words) for c in touched))
        if not (_YES.search(whole) or (answered and _AGREES.search(whole))):
            return Refusal("isso não é uma confirmação de que a adaptação funciona", fix)
        if not (subject.in_speech(whole) or way & _stems(whole) or answered):
            return Refusal(f"essas palavras não falam de como fazer sem {subject.label}", fix)
        if not answered and not _DOES_IT.search(whole):
            return Refusal("ela não disse que faz desse jeito", fix)
    return None


def _leaves_the_dish(clauses: list[_Clause], dish: str) -> bool:
    """ "Deixa pra lá", "deixa 14,90 pra lá", "o bife deixa pra lá". In "quero esse, deixa a lasanha pra lá" she leaves another thing."""
    said = _told(clauses)
    for match in _LEAVES_IT.finditer(said):
        left = match[1]
        if not left:
            clause = next((c.words for c in clauses if match[0] in c.words), said)
            before = _LEFT_BEFORE.search(clause[: clause.find(match[0])].strip()) if match[0] in clause else None
            left = before[1] if before else ""
        words = [w for w in left.split() if w not in _NOTHING_ELSE]
        if not words or any(w.isdigit() or w in _WORDS or _stems(w) & _stems(dish) for w in words):
            return True
    return False


def accepts(heard: Heard, dish: str, others: list[str] | None = None) -> Refusal | None:
    """She wants to cook this dish: in so many words, or with a short yes to an offer of it."""
    clauses = _clauses(heard.message)
    fix = "ofereça o prato com as compras e o custo, e espere ela dizer que quer"
    asked = norm(heard.asked)
    other_dishes = set().union(*(_stems(name) for name in others or [])) - _stems(dish)
    offered = "?" in heard.asked and bool(_OFFER.search(asked) or set(_key_words(dish)) & set(asked.split()))
    about_price = _asks_about_price(heard.asked)
    said = _told(clauses)
    cautious: Refusal | None = None
    for first, last in _places(clauses, heard.quote):
        touched, sentence, _ = _around(clauses, first, last)
        touched, sentence = (_fair_for_this_dish(part, dish) for part in (touched, sentence))
        ordered = any(_puts_on_the_menu(c, dish, others or []) for c in touched)
        touched, sentence = (
            [replace(c, words=_puts_on_the_menu(c, dish, others or []) or c.words) for c in part] for part in (touched, sentence)
        )
        remarked = _without_remarks(sentence)
        aside = remarked != sentence
        touched, sentence = _without_remarks(touched) if aside else touched, remarked
        text = _told(touched)
        if _negative(text) or _leaves_the_dish(clauses, dish):
            return Refusal("nessa frase ela disse que não", fix)
        priced = _takes_at_a_price(sentence, heard.asked, dish)
        if about_price and not _TO_TAKE.search(text) and not priced:
            return Refusal(
                "ela respondeu sobre o preço, e isso não é um aceite", "pergunte se ela quer colocar este prato no cardápio"
            )
        whole = _told(sentence)
        if _FAIR_PRICE.search(whole) and _only_offered_prices(sentence, heard.asked):
            aside = aside or bool(_FAIR_PRICE.search(text)) or _negative(whole) or not _WISH.search(text)
            text, whole = (_FAIR_PRICE.sub(" ", words) for words in (text, whole))
        if _BEFORE_HER_DAY.search(whole) and not _ASKS_A_FAVOUR.search(whole):
            aside = True
            text, whole = (_BEFORE_HER_DAY.sub(" ", words) for words in (text, whole))
        if _UNSURE.search(text) or _HYPOTHESIS.search(text):
            return Refusal("ela ainda está em dúvida, e isso não é um aceite", fix)
        if _CONDITION.search(whole) or _STILL_TO_ASK.search(said):
            return Refusal("ela pôs uma condição, e isso ainda não é um aceite", "resolva a condição com ela e pergunte de novo")
        if touched[0].question and not _WISH.search(text):
            return Refusal("isso é uma pergunta dela, não um aceite", fix)
        before_deciding = re.search(r"\bver\b", text) and _ANOTHER_WISH.search(asked)
        another = _ANOTHER_WISH.search(_BECAUSE.sub(" ", whole))
        if another or before_deciding or (_BROWSING.search(whole) and not _FIRM.search(whole)):
            return Refusal("ela quer ver outra coisa antes, e isso não é um aceite", fix)
        wishes = [c.words for c in touched if _WISH.search(c.words)] or [c.words for c in sentence if _WISH.search(c.words)]
        if any(_wants_something_else(words, dish) for words in wishes) or (
            other_dishes & _stems(whole) and not _stems(dish) & _stems(whole)
        ):
            return Refusal("ela falou de outra coisa", "pergunte se ela quer este prato, ou registre o prato que ela pediu")
        if _about_another(said, heard.asked, dish, others):
            return Refusal("a pergunta era sobre outro prato", "pergunte se ela quer este prato, dizendo o nome dele")
        named = bool(_stems(whole)) and _stems(whole) <= _stems(dish)
        chosen = _GO_AHEAD.search(whole) or _CHOOSES.search(whole) or named or priced
        if not _ACCEPT.search(whole) and not ordered and not (offered and chosen):
            return Refusal("isso não é um aceite deste prato", fix)
        if aside or not wishes and _unknown(_BECAUSE.sub(" ", whole).split(), dish, _WITH_A_YES):
            cautious = cautious or Refusal("ela disse mais do que um sim, e isso pode não ser um aceite", fix, soft=True)
    return cautious


def _fair_for_this_dish(clauses: list[_Clause], dish: str) -> list[_Clause]:
    """ "Acho um preço justo para o bolo de pote", about the bolo de pote, reads as "acho um preço justo"."""

    def short(words: str) -> str:
        match = _FAIR_FOR.fullmatch(words)
        if not match:
            return words
        opinion, _, whom = match.groups()
        hers = whom in ("mim", "nos")
        this = all(w in _THIS_DISH or (_stems(w) and _stems(w) <= _stems(dish)) for w in whom.split())
        return opinion if hers or this else words

    return [replace(c, words=short(c.words)) for c in clauses]


def _puts_on_the_menu(clause: _Clause, dish: str, others: list[str]) -> str | None:
    """Her order to put this dish on the menu, without the price beside it. Not when the name she used fits another dish too."""
    match = None if clause.question else _ON_THE_MENU.fullmatch(clause.words)
    stems = set().union(*(_stems(w) for w in match[2].split() if w not in _THIS_DISH)) if match else set()
    if not stems or not stems <= _stems(dish) or any(stems <= _stems(name) for name in others):
        return None
    return match[1]


def _without_remarks(clauses: list[_Clause]) -> list[_Clause]:
    """What is left of her words without a remark beside them. The same clauses when a remark is all there is, or when it holds the yes back."""
    if _NOT_JUST_A_REMARK.search(" ".join(c.words for c in clauses)):
        return clauses
    left = [replace(c, words=words) for c in clauses if (words := _REMARK.sub("", c.words).strip())]
    return left or clauses


def _takes_at_a_price(sentence: list[_Clause], asked: str, dish: str) -> bool:
    """ "14,90" answers "por qual desses preços você quer colocar o prato no cardápio?": one of the prices shown, and nothing else said."""
    questions = [norm(q) for q in re.findall(r"[^.!?\n]+(?=\?)", asked)]
    if not questions or not (
        _WHICH_PRICE.search(questions[-1]) and _TO_TAKE.search(questions[-1]) and "quer" in questions[-1].split()
    ):
        return False
    named = set().union(*(prices(c.raw) for c in sentence))
    return len(named) == 1 and named <= _offered(asked) and _only_the_price(" ".join(c.words for c in sentence), dish)


def _only_the_price(said: str, dish: str) -> bool:
    known = _BESIDE_A_PRICE | set(_WORDS) | _MONEY_WORDS
    words = [w for w in _BY_ITS_PLACE.sub(" ", said).split() if w not in known and not w.isdigit()]
    return all(_stems(w) and _stems(w) <= _stems(dish) for w in words)


def _asked_with_the_burners(asked: str) -> bool:
    return bool(_HOW_MANY_BURNERS.search(norm(asked)))


def _counts_the_burners(sentence: list[_Clause], asked: str, feminine: bool = False) -> bool:
    """ "Tenho 4" after "tem forno? quantas bocas acendem?" counts the burners. A yes to the oven comes before the number, or is "um"."""
    if not _asked_with_the_burners(asked):
        return False
    if feminine and _one_tool(sentence) and not any(_EITHER_ONE.search(c.words) or _THE_OTHERS.search(c.words) for c in sentence):
        return False
    before = []
    for clause in sentence:
        if count := _A_COUNT.search(clause.words):
            sim = re.search(r"\bsim\b", clause.words[: count.start()])
            return not (
                sim or any(_YES_BY_ITSELF.fullmatch(w) for w in before) or any(_THE_OVEN_ONE.search(c.words) for c in sentence)
            )
        before.append(clause.words)
    return False


def _asked_for_a_feminine_tool(asked: str) -> bool:
    question = norm(asked)
    return any(catalog.subject(key, key).in_question(question) for key in _FEMININE_TOOLS) and _asked_with_the_burners(asked)


def _without_the_tool(said: list[_Clause], sentence: list[_Clause], subject: Subject, asked: str) -> list[_Clause]:
    """ "Tenho uma sim, uso 4": the "uma" is the pan she was asked about, and only the 4 is about the burners."""
    if not _asked_for_a_feminine_tool(asked) or any(_THE_OTHERS.search(c.words) for c in sentence):
        return said
    rest = [c for c in said if not _THE_TOOL_ONE.search(c.words)]
    return rest if any(_counts(c, subject, asked, explicit=e) for c in rest for e in (True, False)) else said


def _one_tool(sentence: list[_Clause]) -> bool:
    return any(_THE_TOOL_ONE.search(c.words) for c in sentence)


def _answers_the_oven(sentence: list[_Clause], asked: str) -> bool:
    """ "Tenho um, funciona bem" after both questions is one oven, and "tenho uma" is one pan. Neither tells the burners."""
    if _asked_for_a_feminine_tool(asked):
        others = (_ONE.sub(" ", c.words) for c in sentence)
        if (_one_tool(sentence) or any(_EITHER_ONE.search(c.words) for c in sentence)) and not any(map(_A_COUNT.search, others)):
            return True
    oven = catalog.subject("forno", "forno").in_question(norm(asked))
    counted = any(_A_COUNT.search(c.words) for c in sentence)
    return oven and not counted and any(_THE_OVEN_ONE.search(c.words) for c in sentence)


def _only_offered_prices(sentence: list[_Clause], asked: str) -> bool:
    """ "Acho que 15 é um preço justo" after an offer of R$ 17,90 is another price, and not praise."""
    said = {n for c in sentence for n in prices(c.raw) if n > 2}  # "um preço justo" counts nothing
    return said <= prices(asked)


def took_it(heard: Heard, dish: str, others: list[str], foods: list[str], opening: bool = False) -> bool:
    """An earlier message that looks like a yes to this dish: a yes to an offer of it, or words that name it.

    It is a filter, not a proof: the reader sees the conversation from here on, and judges first if that yes was for this dish. ``foods`` are
    the ingredients: "arroz" alone may be the food and not the "arroz com frango". In the ``opening`` message, the one that brings her recipe,
    "quero vender" is the subject of the talk and not a yes.
    """
    if not norm(plain_speech(heard.quote)) or accepts(heard, dish, others) is not None:
        return False
    mine, shared = _stems(dish), _stems_of(others)
    alone = mine - shared - _stems_of(foods)  # words that only this dish has

    def names_it(text: str) -> bool:
        said = _stems(text)
        return not said & (shared - mine) and bool(said & alone or (mine and mine <= said))

    said = norm(heard.quote)
    if _stems(said) & (shared - mine):
        return False
    takes = _TO_TAKE.search(said) or (_WISH.search(said) and not _TO_BUY.search(said))
    if opening:
        takes = _FIRM.search(said) or "cardapio" in said
    if takes and (names_it(said) or (_THIS_ONE.search(said) and names_it(heard.message))):
        return True
    questions = [norm(q) for q in re.findall(r"[^.!?\n]+(?=\?)", heard.asked)]
    return any(
        _offers(q, mine) and (names_it(q) or (not _stems(q) & (mine | shared) and names_it(heard.asked))) for q in questions
    )


def _offers(question: str, dish: set[str]) -> bool:
    """ "Quer colocar o arroz com frango no cardápio?", "Vamos de arroz com frango?": every other word makes it a question about something else."""
    opening = _OFFERS.search(question)
    words = question[opening.start() :].split() if opening else []
    return bool(words) and all(w in _IN_AN_OFFER or _stems(w) & dish for w in words)


def _about_another(said: str, asked: str, dish: str, others: list[str] | None) -> bool:
    """Her words, or the question when they name no dish, are about another dish and not about this one."""
    mine = _stems(dish)
    theirs = set().union(*(_stems(name) for name in others or [])) - mine
    questions = " ".join(m[1] for m in _SENTENCES.finditer(asked) if "?" in m[2])
    for text in (said, questions, asked):
        if _stems(text) & (mine | theirs):
            return not _stems(text) & mine
    return False


def _asks_about_price(asked: str) -> bool:
    """Prices are in question and the dish is not. "Quer ver os preços antes de colocar no cardápio?" does not offer the dish."""
    questions = [norm(q) for q in re.findall(r"[^.!?\n]+(?=\?)", asked)]
    offers = [q for q in questions if (take := _TO_TAKE.search(q)) and not _TO_SEE.search(q[: take.start()])]
    return not offers and any(_PRICE_TALK.search(q) for q in questions)


def _wants_something_else(words: str, dish: str) -> bool:
    """A word after "quero" that does not point to this dish: "quero cancelar", "quero uma receita de lasanha"."""
    wish = _WISH.search(_BECAUSE.sub("", words))
    return bool(wish) and _unknown(wish[1].split(), dish)


def _unknown(words: list[str], dish: str, more: set[str] = frozenset()) -> bool:
    """One of the words neither points to this dish nor is small talk. Refusing what is unknown leaves no list of refusals to complete."""
    known = _WISH_FILLER | _WISH_FOR_IT | more | set(_WORDS) | set(norm(dish).split()) | _MONEY_WORDS
    said = [w for w in words if w not in known and not w.isdigit()]
    return any(not _stems(w) or not _stems(w) <= _stems(dish) for w in said)


def buys(heard: Heard) -> Refusal | None:
    """She has a kind of the ingredient at home and says she will buy the one of the recipe anyway."""
    again = "pergunte se ela usa o que tem em casa ou prefere comprar"
    clauses = _clauses(heard.message)
    for first, last in _places(clauses, heard.quote):
        touched, _, _ = _around(clauses, first, last)
        text = " ".join(c.words for c in touched)
        if touched[0].question:
            return Refusal("isso é uma pergunta dela, não uma escolha", again)
        if re.search(r"\bnao (quero|vou|preciso|precisa|vale|da para|da pra)( \w+)? compr", text) or not _TO_BUY.search(text):
            return Refusal("ela não disse que prefere comprar", again)
    return None


def chose_price(heard: Heard, price: Decimal, dish: str = "", others: list[str] | None = None) -> Refusal | None:
    clauses = _clauses(heard.message)
    said = " ".join(c.words for c in clauses)
    if _about_another(said, heard.asked, dish, others):
        return Refusal("ela falava de outro prato", "pergunte o preço deste prato, dizendo o nome dele")
    about_it = _without_other_costs(clauses, dish)
    if _LATER.search(about_it) or _WEIGHING.search(about_it) or _TWO_PRICES.search(heard.message):
        return Refusal("ela ainda não escolheu um preço", "mostre a conta e espere ela escolher")
    for first, last in _places(clauses, heard.quote):
        touched, _, _ = _around(clauses, first, last)
        if any(_HYPOTHESIS.search(c.words) for c in touched):
            return Refusal("ela está simulando, ainda não escolheu", "mostre a conta com price_scenarios e o campo prices")
        if touched[0].question and not _DECIDES.search(" ".join(c.words for c in touched)):
            return Refusal("isso é uma pergunta dela, ainda não escolheu", "responda e espere ela escolher")
        if touched[0].question and re.search(r"\bou (e|eh|fica|ta|seria)\b", " ".join(c.words for c in touched)):
            return Refusal("ela ainda está em dúvida sobre o preço", "responda e espere ela escolher")
    holding = [c for c in clauses if price in prices(c.raw)]
    if holding and all(_sets_aside(c, price) for c in holding):
        return Refusal(f"ela não quis {brl(price)}", "mostre outras opções com price_scenarios")
    if holding and all(
        _THEIR_PRICE.search(c.words) or re.search(rf"(?<![\d,.]){price.normalize():f}{_COUNTED}", norm(c.raw)) for c in holding
    ):
        return Refusal(f"ela falou de {brl(price)}, mas não escolheu esse preço", "pergunte por quanto ela quer vender")
    if price in prices(heard.message):
        if price in _profits(heard.asked) and _only_the_price(said, dish):
            return Refusal(f"{brl(price)} não é um dos preços que você mostrou", "pergunte por qual dos preços ela quer vender")
        return None
    if (
        _PICK.search(norm(heard.message))
        and not _negative(_told(_clauses(heard.quote)))
        and price in _picked(heard.asked, norm(heard.message))
    ):
        return None
    return Refusal(f"ela não disse {brl(price)}", "confirme o valor com ela antes de guardar")


def _without_other_costs(clauses: list[_Clause], dish: str) -> str:
    """Her words without a whole sentence about looking at packaging or gas later, when another sentence agrees to a price."""
    sentences: dict[int, list[_Clause]] = {}
    for clause in clauses:
        sentences.setdefault(clause.sentence, []).append(clause)

    def another_cost(sentence: list[_Clause]) -> bool:
        words = " ".join(c.words for c in sentence)
        looks = _OTHER_COST.search(words) and _LOOKS_LATER.search(words) and _NOT_NOW.search(words)
        return bool(looks) and not sentence[0].question and not _CALM_DOWN.search(words) and set(words.split()) <= _IN_A_LOOK

    kept = [s for s in sentences.values() if not another_cost(s)]
    agreed = any(
        any(prices(c.raw) for c in s)
        and not s[0].question
        and (_GO_AHEAD.search(words) or _FIRM.search(words) or _CHOOSES.search(words))
        and _only_the_price(words, dish)  # "pode ser R$ 14,90 se a conta fechar" agrees to nothing yet
        for s in kept
        for words in [" ".join(c.words for c in s)]
    )
    return " ".join(c.words for s in (kept if agreed else sentences.values()) for c in s)


def _sets_aside(clause: _Clause, price: Decimal) -> bool:
    """She names the price to turn it down: "12,90 ninguém paga", "10 em vez de 12,90"."""
    words = _NOT_TOO_MUCH.sub(" ", clause.words)
    if _negative(words) or "ninguem" in words.split() or _TOO_MUCH.search(words):
        return True
    return price not in prices(_SET_ASIDE.sub(" ", clause.raw))


def _picked(asked: str, said: str) -> set[Decimal]:
    """The prices that "a do meio", "a mais barata" or a plain "pode ser" point to. Empty when it could be more than one."""
    options = _options(asked)
    for pattern, choose in _POSITIONS:
        if re.search(pattern, said):
            return {choose(options)} if len(options) > 1 and (not pattern.startswith("meio") or len(options) % 2) else set()
    questions = [m[1] for m in _SENTENCES.finditer(asked) if "?" in m[2] and money_in(m[1])]
    if questions and " ou " not in f" {norm(questions[-1])} ":
        return set(_amounts(questions[-1])[:1])
    return set(options) if len(options) == 1 else set()


def _options(asked: str) -> list[Decimal]:
    """The prices offered, in order: the first one of each table row or line that starts with a price, or the sentence that lists them."""
    rows = [price for price, _ in _table(asked)]
    lines = rows if len(rows) > 1 else [line[0] for line in _priced_lines(asked)]
    if len(lines) > 1:
        return lines
    listed = [_amounts(m[1]) for m in _SENTENCES.finditer(asked)]
    longest = max(listed, key=len, default=[])
    return longest if len(longest) > 1 else sorted(money_in(asked))


def _offered(asked: str) -> set[Decimal]:
    """The prices offered, without the profit, the fee and the costs told beside them."""
    leads = _leads(asked)
    if len(leads) > 1:
        return {lead for lead, _ in leads}
    offered: set[Decimal] = set()
    for sentence in _SENTENCES.finditer(asked):
        offered |= _offered_in(sentence[1])
    return offered - _profits(asked)


def _table(asked: str) -> list[tuple[Decimal, list[Decimal]]]:
    """Each row of a table: its price and the other amounts. The header tells which column is the price, when it can."""
    header, rows = _grid(asked)
    named = next((i for i, cell in enumerate(header) if _PRICE_COLUMN.search(cell) and not _PROFIT_COLUMN.search(cell)), None)
    found = []
    for row in rows:
        cells = [(i, amount) for i, cell in enumerate(row) for amount in _amounts(cell)]
        if not cells:
            continue
        likely = [c for c in cells if c[0] == named] or [
            c for c in cells if c[0] >= len(header) or not _PROFIT_COLUMN.search(header[c[0]])
        ]
        lead = (likely or cells)[0]
        found.append((lead[1], [amount for i, amount in cells if (i, amount) != lead]))
    return found


def _grid(asked: str) -> tuple[list[str], list[list[str]]]:
    """The header and the rows of a table. With "Lucro" at the start of a row the prices run sideways, so it is turned."""
    rows = [line.strip().strip("|").split("|") for line in asked.splitlines() if line.strip().startswith("|")]
    header = [norm(cell) for cell in rows[0]] if rows and not money_in(" ".join(rows[0])) else []
    labels = [norm(row[0]) for row in rows if money_in(" ".join(row[1:])) and not money_in(row[0])]
    in_the_header = any(_PRICE_COLUMN.search(cell) or _names_the_profit(cell) for cell in header)
    if any(_names_the_profit(label) for label in labels) and not in_the_header:
        width = max(len(row) for row in rows)
        rows = [[row[i] if i < len(row) else "" for row in rows] for i in range(width)]
        header = [norm(cell) for cell in rows[0]]
    return header, rows


def _names_the_profit(cell: str) -> bool:
    """ "Lucro" and "Você recebe", and not the option called "Mais lucro"."""
    return bool(_PROFIT_COLUMN.search(cell)) and not _COMPARED.search(cell)


def _in_profit_columns(asked: str) -> set[Decimal]:
    header, rows = _grid(asked)
    columns = [i for i, cell in enumerate(header) if _PROFIT_COLUMN.search(cell) and not _PRICE_COLUMN.search(cell)]
    return {amount for row in rows for i in columns if i < len(row) for amount in _amounts(row[i])}


def _leads(asked: str) -> list[tuple[Decimal, list[Decimal]]]:
    """The rows of a table, or the lines that start with a price: that price and the other amounts beside it."""
    rows = _table(asked)
    if len(rows) > 1:
        return rows
    return [(line[0], line[1:]) for line in _priced_lines(asked)]


def _priced_lines(asked: str) -> list[list[Decimal]]:
    """The amounts of each line that starts with a price. "R$ ____", a blank for her to fill, has none."""
    return [amounts for line in asked.splitlines() if _LEADING_PRICE.match(line) and (amounts := _amounts(line))]


def _amounts_in(found: list[re.Match]) -> set[Decimal]:
    return set().union(*(money_in(m[0]) for m in found))


def _profits(asked: str) -> set[Decimal]:
    """The amounts told as profit, fee or cost. An amount that nothing marks is left out, so a clear price of hers is never lost."""
    leads = _leads(asked)
    prices_told = {lead for lead, _ in leads if len(leads) > 1}
    named = {amount for m in _CALLED_THE_PRICE.finditer(asked) for amount in money_in(m[1])}
    told = {other for lead, others in leads for other in others if len(leads) > 1 and other < lead}
    told |= _in_profit_columns(asked)
    for sentence in _SENTENCES.finditer(asked):
        text = sentence[1]
        if text.strip().startswith("|"):
            continue
        found = list(_AN_AMOUNT.finditer(text))
        sold: list[Decimal] = []  # the prices so far in the sentence
        previous, end = False, 0
        for i, amount in enumerate(found):
            before, value = norm(text[end : amount.start()]), min(money_in(amount[0]), default=Decimal(0))
            following = norm(text[amount.end() : found[i + 1].start()]) if i + 1 < len(found) else ""
            marked = bool(_IS_PROFIT.search(before)) and not _SELLS_FOR.search(before)
            priced = any(value < price for price in named - _amounts_in(found))
            marked = marked and not _is_her_price(text[end : amount.start()], text[amount.end() :], bool(sold), priced)
            marked = marked or _told_as_profit(text[amount.end() :]) and not _SUGGESTS.search(before)
            marked = marked or bool(_GIVES.search(before)) and any(value < price for price in sold)
            opened = norm(text[: found[0].start()]).endswith("com")
            marked = marked or opened and bool(_LEAVES_HER.fullmatch(before)) and any(value < price for price in sold)
            pointed = (
                i == 1 and _POINTS_TO.fullmatch(text[end : amount.start()]) and (len(leads) > 1 or ">" in text or "→" in text)
            )
            lowered = bool(_LOWERED.search(norm(text[: found[0].start()])))
            both = _ON_WHICH_OCCASION.match(text[amount.end() :]) and any(value > price / 2 for price in sold)
            pointed = pointed and not lowered and not both
            marked = marked or bool(pointed) and all(value < price for price in sold)
            earns = _IS_PROFIT.search(following) or _GIVES.search(
                following
            )  # "… e R$ 14,90 lucra R$ 4,11": the price of the next pair
            listed = (
                previous and not earns and before in ("", "ou", "e") and all(value < price for price in sold)
            )  # "lucra 4,11, 6,81 ou 9,51"
            # "Com R$ 17,90, R$ 6,81": the price and, beside it, the profit
            beside = i == 1 and len(found) == 2 and not before and all(value < price for price in sold)
            beside = beside and opened
            previous, end = marked or listed or beside, amount.end()
            told.add(value) if previous else sold.append(value)
        prices_told |= set(sold)
    return told - prices_told


def _is_her_price(before: str, rest: str, sold: bool, priced: bool = False) -> bool:
    """What the client pays, in words that could be a cost: "já com a taxa, R$ 14,90", "a marmita custa R$ 14,90 para o cliente".

    ``before`` and ``rest`` are the text around the amount, and ``sold`` says that a price came before it in the sentence.
    ``priced`` says that a higher amount is called the price in another place, so this one may be a cost.
    """
    words = norm(before)
    fee = None if sold else _FEE_INSIDE.search(words)
    if fee and not (priced and _WITH_A_COST.search(fee[0])):
        return True
    if _MORE_OR_LESS_PROFIT.search(words) and before.rstrip().endswith(",") and _WHAT_IT_LEAVES.match(rest):
        return True
    if not _COSTS.search(words):
        return False
    after = re.sub(rf"^(?:\s*(?:,|ou\b|e\b)?\s*(?:{_AN_AMOUNT.pattern}))*", "", rest)
    clause = re.split(r"\b(?:e|mas)\b", words)[-1]
    near = f"{clause} {norm(_NEW_CLAUSE.split(after)[0])}"
    if _FOR_THE_BUYER.search(near):
        near = _A_PORTION.sub(" ", near)  # "para o cliente, a porção custaria R$ 14,90"
    if _HER_COST.search(near):
        return False
    return bool(_WHO_BUYS.search(near)) or bool(_WOULD_COST.search(words)) and not priced and not _HER_COST.search(norm(rest))


def _told_as_profit(rest: str) -> bool:
    """ "R$ 4,11 de lucro", "R$ 4,11 para o seu bolso"; "R$ 14,90 dá lucro de…" is the price."""
    return bool(_OF_PROFIT.match(norm(rest))) and not _IT_GIVES.match(rest)


def _offered_in(sentence: str) -> set[Decimal]:
    """ "Com R$ 14,90 você lucra R$ 4,11" and "Com R$ 17,90, R$ 6,81" offer one price each; "R$ 14,90, R$ 17,90 ou R$ 20,90" offers three."""
    found = list(_AN_AMOUNT.finditer(sentence))
    runs: list[list[re.Match]] = []
    for amount in found:
        gap = norm(sentence[runs[-1][-1].end() : amount.start()]) if runs else "start"
        if gap in ("", "ou", "e"):
            runs[-1].append(amount)
        else:
            runs.append([amount])
    offered, start = set(), 0
    for run in runs:
        before, after = norm(sentence[start : run[0].start()]), norm(sentence[run[-1].end() :])
        opens, start = start, run[-1].end()
        hers = _SELLS_FOR.search(before) or _is_her_price(
            sentence[opens : run[0].start()], sentence[run[-1].end() :], bool(offered)
        )
        if _NOT_THE_PRICE.search(before) and not hers or _OF_PROFIT.match(after):
            continue
        beside = len(run) == 2 and not norm(sentence[run[0].end() : run[1].start()])  # the price and, beside it, the profit
        offered |= set().union(*(money_in(m[0]) for m in (run[:1] if beside else run)))
    return offered


def _amounts(text: str) -> list[Decimal]:
    return [amount for piece in re.split(r"(?=R\$)", text) for amount in sorted(money_in(piece))]


_POSITIONS = [
    (r"meio(?! d[ao]\b)", lambda p: sorted(p)[len(p) // 2]),
    (r"\b(mais (barat|baix)[oa]|menor)\b", min),
    (r"\b(mais (car|alt)[oa]|maior)\b", max),
    (r"\bprimeir[oa]\b", lambda p: p[0]),
    (r"\bsegund[oa]\b(?! (feira|eu|que vem))", lambda p: p[1]),
    (r"\bterceir[oa]\b", lambda p: p[min(2, len(p) - 1)]),
    (r"\bultim[oa]\b", lambda p: p[-1]),
]


def said_price(heard: Heard, price: Decimal) -> Refusal | None:
    """The price is in her message, or in the question she has just answered with a yes."""
    if price in prices(heard.message):
        return _not_todays(heard.message, price)
    if (
        price in money_in(heard.asked)
        and _YES.search(norm(plain_speech(heard.quote)))
        and not _negative(_told(_clauses(heard.quote)))
    ):
        return None
    return Refusal(f"ela não disse {brl(price)}", "use o preço que ela falou, ou pergunte de novo")


def _not_todays(message: str, price: Decimal) -> Refusal | None:
    """She wrote the number, but not as what the thing costs today: denied, old, hoped for, counted or guessed."""
    clauses = _clauses(message)
    holding = [c for c in clauses if price in prices(c.raw)]
    if not holding:
        return None
    counted = rf"\b(preciso( de)?|precisa( de)?|leva|usa|vao|sao) {price.normalize():f}\b(?! (reais|real|conto))"
    if all(
        _negative(c.words)
        or _IF_FOUND.search(c.words)
        or re.search(counted, c.words)
        or price not in prices(_OLD_PRICE.sub(" ", c.raw))
        for c in holding
    ):
        return Refusal(f"ela não disse que custa {brl(price)} hoje", "pergunte o preço de hoje e guarde o que ela falar")
    sentences = {c.sentence for c in holding}
    if any(_GUESS.search(c.words) for c in clauses if c.sentence in sentences):
        return Refusal(f"ela não tem certeza de {brl(price)}", "guarde como source estimate, ou peça para ela conferir")
    return None


def said_number(heard: Heard, value: int) -> Refusal | None:
    if value in numbers(heard.message) or (value in numbers(heard.asked) and _YES.search(norm(plain_speech(heard.quote)))):
        return None
    return Refusal(f"ela não disse o número {value}", "pergunte a quantidade e guarde o número que ela falar")


def said_quantity(heard: Heard, value: Decimal, unit: str) -> Refusal | None:
    """A stock or a package size, also when the model converted kilos to grams or she said half of something."""
    words, said = norm(heard.message), numbers(heard.message)
    scaled = {value, value * 1000, value / 1000}
    half = bool(re.search(r"\bmei[oa]\b", words)) and any(s % 1 == Decimal("0.5") or s == 500 for s in scaled)
    if said & scaled or half or (value == 0 and _negative(words)):
        return None
    return Refusal(f"ela não disse {_written(value)} {unit}".strip(), "use a quantidade que ela falou, ou pergunte de novo")


def changes(heard: Heard, ingredient: str) -> Refusal | None:
    """She asked for this change in the recipe, or agreed when the agent proposed it."""
    words = {_singular(w) for w in _key_words(ingredient)}
    said, asked = ({_singular(w) for w in norm(text).split()} for text in (heard.message, heard.asked))
    if words & said or (words & asked and (_GO_AHEAD.search(norm(heard.quote)) or figures(heard.quote))):
        return None
    return Refusal(f"essas palavras não falam de {ingredient}", "use o que está na página, ou pergunte se ela quer mudar")


def numbers(text: str) -> set[Decimal]:
    """Numbers written with digits or words, such as ``cento e vinte``."""
    found = set(numbers_in(text))
    total, previous = 0, 0
    for word in [*norm(text).split(), "."]:
        value = _WORDS.get(word)
        if value and previous >= 20 and value < (100 if previous >= 100 else 10):
            total += value
        elif word != "e" or not total:
            if total:
                found.add(Decimal(total))
            total = value or 0
        previous = value or (previous if word == "e" else 0)
    return found


def prices(text: str) -> set[Decimal]:
    """Numbers of the text, read also as reais and cents: ``cinco e noventa e nove`` is 5.99, and not 5.90."""
    text = cents_joined(text)
    found = numbers(text)
    words = join_numbers([w for w in norm(text).split() if w not in ("reais", "real")])
    for (reais, joint), cents in zip(pairwise(words), words[2:], strict=False):
        if joint == "e" and isinstance(reais, int) and isinstance(cents, int) and 10 <= cents < 100:
            found.add(Decimal(reais) + Decimal(cents) / 100)
    return found


def join_numbers(words: list[str]) -> list[str | int]:
    """The words with each number as one item: ``vinte e dois e cinquenta`` is 22, "e", 50."""
    items: list[str | int] = []
    for word in words:
        value = number_word(word)
        if value is None:
            items.append(word)
            continue
        tens = items[-2] if not word.isdigit() and len(items) > 1 and items[-1] == "e" else None
        if isinstance(tens, int) and (
            value < 10 and tens >= 20 and tens % 10 == 0 or value < 100 and tens >= 100 and tens % 100 == 0
        ):
            items[-2:] = [tens + value]
        else:
            items.append(value)
    return items


# ------------------------------------------------------------------- the rules


def _affirmed(
    subject: Subject,
    clauses: list[_Clause],
    first: int,
    touched: list[_Clause],
    sentence: list[_Clause],
    after: list[_Clause],
    question: str,
) -> Refusal | None:
    asked = subject.in_question(norm(question))
    again = f"pergunte direto sobre {subject.label} e guarde a resposta"
    if _only_asks(touched, sentence):
        return Refusal("isso é uma pergunta dela, não uma resposta", again)
    said = " ".join([*_governing(clauses, first), _told(touched)])
    if subject.key == "gas" and _asks_beyond_today(subject, question):
        rest = [words for c in sentence if (words := _NO_SWAP.sub(" ", c.words).strip())]
        if rest and all(_CLEARLY_HAS_GAS.fullmatch(words) for words in rest):
            said = _NO_SWAP.sub(" ", said)
    if _negative(said):
        return Refusal("nessa frase ela disse que não", f"se ela não tem {subject.label}, guarde status no")
    about = [c for c in [*sentence, *after] if subject.key in (names := catalog.mentioned(c.words)) or not names]
    own = [*touched, *(c for c in sentence if subject.key in catalog.mentioned(c.words))]
    if refusal := _not_today(subject, own, sentence):
        return refusal
    if subject.key == "gas" and _gas_is_a_plan(subject, touched, [*sentence, *after]):
        return _only_a_plan(subject)
    if any(_broken(c.words) or _RUNS_OUT.search(c.words) or (not subject.technique and _poorly(c.words)) for c in about):
        ending = "guarde status no, proponha cozinhar tudo hoje, de uma vez, e guarde o sim dela em workaround"
        way = ending if subject.key == "gas" else "confirme se está funcionando hoje"
        return Refusal(f"ela contou um problema com {subject.label}", way)
    catch = (
        not subject.technique
        and subject.key != "espaco_geladeira"
        and any(_has_a_catch(c, subject) for c in about if c in sentence or _opens(c, after))
    )
    if any(_UNSURE.search(c.words) for c in about if c in sentence):
        return Refusal("ela não deu certeza", "pergunte de um jeito concreto: já usou? já fez? como ficou?")
    whole = " ".join(c.words for c in sentence)
    if subject.key == "espaco_geladeira" and any(_NO_ROOM.search(c.words) for c in about if c in sentence):
        return Refusal(
            "ela contou que falta espaço", "se não cabe, guarde status no; se cabe uma parte, pergunte quantas porções"
        )
    if subject.technique and _BOUGHT.search(_LEFT_READY.sub(" ", whole)):
        return Refusal("ela contou que compra pronto", again)
    if subject.technique and not asked and not _does(subject, whole):
        return Refusal(f"ela não disse que já fez {subject.label}", again)
    knows = subject.technique and (_KNOWS_HOW.search(whole) or re.search(r"\bdeu (?:muito )?certo\b", whole))
    said_yes = knows or _YES.search(whole) or _NO_TROUBLE.search(whole)
    said_yes = said_yes or (subject.key in _YES_TO and _YES_TO[subject.key].search(whole))
    if catch:  # with her yes in the sentence the catch may be a misreading, and a second reading may lift it
        return Refusal(f"ela pôs um porém em {subject.label}", "pergunte se funciona bem hoje", soft=bool(said_yes))
    if not said_yes:
        return Refusal(f"isso não é uma confirmação de {subject.label}", again)
    return None


def _not_today(subject: Subject, own: list[_Clause], sentence: list[_Clause]) -> Refusal | None:
    """Gone, still to be bought, somebody else's, almost finished or gone wrong: none of these is a yes."""
    words = [c.words for c in own]
    whole = " ".join(c.words for c in sentence)
    ask = f"pergunte se ela tem {subject.label} hoje"
    if subject.technique:
        if any(_FAILED.search(_HARMLESS.sub(" ", c.words)) for c in sentence):
            return Refusal("ela contou que não deu certo", "proponha um jeito mais fácil, ou outro prato")
        if _NOT_HERS.search(whole) and not _OWN.search(whole):
            return Refusal("ela contou o que outra pessoa faz", f"pergunte se ela mesma já fez {subject.label}")
        return None
    if any(_GONE.search(_HARMLESS.sub(" ", w)) for w in words) and not any(_GOT_ANOTHER.search(c.words) for c in sentence):
        return Refusal("ela falou do que já teve", ask)
    if any(_TO_GET.search(w) for w in words):
        return Refusal(f"ela ainda precisa resolver {subject.label}", ask)
    if subject.key not in ("gas", "espaco_geladeira") and _plans_to_get(subject, words):
        return _only_a_plan(subject)
    if any(_NOT_HERS.search(_GIVEN.sub(" ", w)) for w in words):
        return Refusal("isso é de outra pessoa", "combine com ela um jeito e guarde o sim dela em workaround")
    short = subject.key in ("gas", "energia") and any(
        _SHORT_OF.search(c.words) or (subject.key == "energia" and _ONE_AT_A_TIME.search(c.words)) for c in sentence
    )
    if short:
        way = (
            "guarde status no e proponha cozinhar tudo hoje, de uma vez"
            if subject.key == "gas"
            else "pergunte se dá para usar um aparelho por vez"
        )
        return Refusal(f"ela contou que {subject.label} é pouco", way)
    return None


def _plans_to_get(subject: Subject, words: list[str]) -> bool:
    """The plan is about this subject, or names nothing: "posso comprar o frango" says nothing about the oven."""
    for said in words:
        if not (plan := _PLAN.search(said)):
            continue
        about = subject.in_speech(said) or set(plan["what"].split()) <= _PLAN_FILLER
        has_one = any(_HAS_ONE.search(w[: plan.start()] if w == said else w) for w in words)
        if about and (_MENDS.search(plan[0]) or not has_one):
            return True
    return False


def _has_arrived(said: str) -> bool:
    """The gas is already at her place. "O frango já comprei" and "chegou o frango" are the food; "chegou e já fiz o feijão" is the gas."""
    if _negative(said) or re.search(r"\bninguem\b", said):
        return False
    names_the_gas = re.search(rf"\b{_THE_GAS}\b", said)
    for came in (*_SWAPPED.finditer(said), *_DELIVERED.finditer(said)):
        before = said[: came.start()]
        cooking = re.search(r"\b(?:fiz|faz\w+|botei|cozinh\w+)\b", before)
        food_first = not names_the_gas and not cooking and re.search(rf"\b{_A_FOOD}\b", before)
        if not food_first and not _GETS_A_FOOD.search(said[came.end() :]):
            return True
    return False


def _gas_is_a_plan(subject: Subject, touched: list[_Clause], clauses: list[_Clause]) -> bool:
    """She will get gas, in the quote or beside it. A refill for later does not undo the gas that she says she has."""

    def plans(clause: _Clause) -> bool:
        if _GAS_SHOP.search(clause.words):
            return True
        plan = _GAS_PLAN.search(_NO_SWAP.sub(" ", clause.words))
        if not plan:
            return False
        before = clause.words[: plan.start()].strip()
        thing = _SOMEBODY_OR_SOMETHING.search(before)
        if thing and (_FROM_THE_SHOP.search(before) or _is_who(before[thing.end() :], plan[0])):
            thing = None
        food = _TO_COOK_WITH.search(_AFTER_OR_FOR_SALE.sub(" ", before))
        if plan[0].startswith("troc") or re.search(
            r"\boutr[oa]\b(?! (?:dia|hora|semana)\b)", plan["what"]
        ):  # "vou no mercado e troco", "e compro outro"
            food = None
        about_nothing = set(plan["what"].split()) <= _PLAN_FILLER and not thing and not food
        return subject.in_speech(clause.words) or (clause in touched and about_nothing)

    found = [c for c in clauses if plans(c)]
    ordered = all(_ORDERED.search(c.words) for c in found) and not any(
        _ON_ITS_WAY.search(c.words) for c in clauses if not _AS_USUAL.search(c.words)
    )
    if not found or (ordered and any(_has_arrived(c.words) for c in clauses)):
        return False
    in_case = {c.sentence for c in clauses if _JUST_IN_CASE.search(c.words)}
    later = all(c.sentence in in_case or _AS_USUAL.search(c.words) for c in found)
    has_gas = any(_GAS_NOW.search(c.words) for c in clauses if c not in found)
    return not (later and has_gas)


def _is_who(between: str, plan: str) -> bool:
    """In "o João amanhã traz" it is who brings it. In "o frango amanhã compro" and "o frango chega" it is what is bought."""
    return bool(_BRINGS.match(plan)) and set(between.split()) <= _PLAN_FILLER - _NOT_WHO | {"ainda"}


def _asks_beyond_today(subject: Subject, asked: str) -> bool:
    """Does the gas last for more than today, and nothing about swapping it."""
    questions = [norm(m[1]) for m in _SENTENCES.finditer(plain_speech(asked)) if "?" in m[2]]
    about = [q for q in questions if subject.in_question(q)]
    return any(_BEYOND_TODAY.search(q) for q in about) and not any(_ASKS_TO_GET.search(q) for q in questions)


def _another_errand(subject: Subject, question: str) -> bool:
    """What she would buy decides it: "comprar frango" is another errand; "trocar o botijão", "comprar outro" and "trocar até as 18h" are not."""
    asks = _ASKS_TO_GET.search(question)
    if not asks or _MENDING.search(asks[0]):
        return False
    rest = question[asks.end() :]
    if subject.in_speech(rest):  # "comprar frango e gás"
        return False
    if _GETS_A_FOOD.search(rest) or _A_FOOD_FIRST.fullmatch(question[: asks.start()].strip()):
        return True
    if subject.in_question(rest) or (subject.key == "gas" and re.search(r"\btroca", asks[0])):
        return False
    bought = _OBJECT_ENDS.split(rest, maxsplit=1)[0].strip()
    return bool(bought) and not _THE_SAME.search(bought)


def _without_other_errands(subject: Subject, question: str) -> str:
    """The question without the part about buying something else, first or last: "você consegue comprar o frango, e o gás dá conta?"."""
    question = _FOOD_AND_THEN_YOU.sub(r"\1 ", question)
    left = " ".join(q for q in _SECOND_QUESTION.split(question) if not _another_errand(subject, q))
    return question if _ONLY_A_NAME.fullmatch(left.strip()) else left  # "o gás e o frango você consegue comprar?" is one errand


def _yes_to_getting(subject: Subject, asked: str, told: str) -> Refusal | None:
    """A "consigo" after "você consegue trocar o botijão?" says that she can swap it, and a "dá sim" after "dá conta, ou precisa trocar?"
    says that she has it."""
    questions = [
        _THAT_SHE_WILL_GET.sub(" ", norm(m[1].replace(",", " e ")))
        for m in _SENTENCES.finditer(plain_speech(asked))
        if "?" in m[2]
    ]
    getting = [
        q for q in (_without_other_errands(subject, q) for q in questions) if subject.in_question(q) and _ASKS_TO_GET.search(q)
    ]
    if not getting or subject.key == "espaco_geladeira" or _negative(told):
        return None
    if any(_ASKS_IF_SHE_HAS.search(half) and not _ASKS_TO_GET.search(half) for q in getting for half in re.split(r"\bou\b", q)):
        if _SAYS_SHE_HAS.search(told) and not _SAYS_SHE_CAN.search(told):
            return None
        return Refusal(
            f"a sua pergunta eram duas, e não dá para saber se ela já tem ou se ainda vai resolver {subject.label}",
            f"pergunte de novo uma coisa só: “{catalog.asking(subject.key, subject.label)}”",
        )
    return None if _HAS_IT.search(told) else _only_a_plan(subject)


def _only_a_plan(subject: Subject) -> Refusal:
    way = "não guarde como sim; pergunte de novo quando ela já tiver resolvido"
    if subject.key == "gas":
        way = "pergunte de novo: “o gás que você tem agora dá conta?”; só guarde status no se ela disser que não, e aí proponha cozinhar depois da troca"
    return Refusal(f"ela ainda vai resolver {subject.label}: é um plano, e não o que ela tem hoje", way)


def _only_asks(touched: list[_Clause], sentence: list[_Clause]) -> bool:
    """In "tenho forno?" she asks. "Tenho forno, né?" and "Tenho forno sim, serve?" tell, and the question is about something else."""
    if not touched[0].question:
        return False
    claims = [c for c in touched if _CLAIM.search(_HAVE_TO.sub(" ", c.words))]
    if not claims:
        return True
    if any(re.search(r"\bsim\b", c.words) or re.search(r"\bne$", c.words) for c in claims):
        return False
    has_it = re.search(r"\b(tenho|temos)\b", claims[0].words)
    later = sentence[next(i for i, c in enumerate(sentence) if c is claims[0]) + 1 :]
    same = [c.words for c in later if c.sentence == claims[0].sentence]
    return not any(_ASKS_BESIDES.search(words) or (has_it and _HOW.search(words)) for words in same)


def _does(subject: Subject, words: str) -> bool:
    """The verb and the technique are together: "faço pão", "o pão eu sempre faço", and not "faço sanduíche com pão"."""
    near, know = (
        r"(?: (?:o|a|os|as|meu|minha|muito|muita|bem|bastante|em|eu|sempre|ja|mesma|direto|um|uma|de)){0,3} ",
        _KNOWS_HOW.pattern,
    )
    speech = rf"\b(?:{subject.speech})\b"
    # "empano", "eu frito pastel", and not "como ovo frito"
    itself = any(
        _KNOWS_HOW.search(m[0]) and (m[0] != "frito" or words[: m.start()] in ("", "eu ")) for m in re.finditer(speech, words)
    )
    return itself or bool(re.search(f"{know}{near}{speech}|{speech}{near}{know}", words))


def _limit(
    heard: Heard, subject: Subject, value: int | None, touched: list[_Clause], sentence: list[_Clause], after: list[_Clause]
) -> Refusal | None:
    """A limit may be rounded down, never above the smallest number she gave for this subject."""
    again = "pergunte o número e guarde o que ela responder"
    asked = _asked_for_limit(heard.asked, subject)
    contradicted = (
        subject.key == "bocas"
        and bool(sentence)
        and _ALL_AT_ONCE.fullmatch(sentence[0].words)
        and _limited_before(heard, sentence[0])
    )
    if (
        subject.key == "bocas"
        and len(sentence) == 2
        and _ALL_AT_ONCE.fullmatch(sentence[0].words)
        and _THE_DISH_FITS.fullmatch(sentence[1].words)
    ):
        if not _only_asks_something_else(heard, sentence[-1].sentence):  # the dish's number is not the limit either
            return Refusal("ela disse mais alguma coisa depois desse número", again)
        sentence = sentence[:1]
        touched = [c for c in touched if c in sentence]
    broken = [c for c in sentence if _broken(c.words) and not _WORKING.search(c.words)]
    said = [c for c in sentence if not _negative(c.words) and c not in broken]
    numbered = [c for c in said if _counts(c, subject, heard.asked, explicit=True)]
    doubtful = [*(numbered or touched), *(c for c in sentence if not catalog.mentioned(c.words))]
    doubtful = [c for c in doubtful if not _DOUBTS_THE_COOKING.fullmatch(c.words)]
    if any(_UNSURE.search(c.words.replace("mais ou menos", "")) or _NOT_ALL.search(c.words) for c in doubtful):
        return Refusal("ela não deu certeza", again)
    found = [f for c in numbered for f in _counts(c, subject, heard.asked, explicit=True) if _is_hers(f, c, heard, asked)]
    if subject.key == "tempo_por_sessao" and any(f.unit.startswith("h") for c in numbered for f in figures(c.raw)):
        found += [  # "2 horas no sábado, na semana só 1": the bare 1 is hours too
            replace(f, value=f.value * 60)
            for c in said
            for f in figures(c.raw)
            if f.before[-1:] == ("so",) and _is_bare(f) and f.value < 10
        ]
    if subject.key == "bocas" and _WHOLE_STOVE.fullmatch(" ".join(c.words for c in sentence)):
        found = [f for f in found if f.value == max(g.value for g in found)]
    if numbered and not found:
        return Refusal(f"esse número é do que a receita usa, não de {subject.label} que ela tem", again)
    values = [f.value for f in found]
    if found and subject.key == "bocas":
        all_work = any(_ALL_WORK.search(c.words) for c in sentence) and not any(_THE_OTHERS.search(c.words) for c in sentence)
        said = [c for c in said if not (all_work and _FOR_ONE_DISH.fullmatch(c.words))]
        values += [f.value for c in said if _WORKING.search(c.words) for f in _counts(c, subject, heard.asked, explicit=False)]
    if subject.key == "bocas":
        said = _without_the_tool(said, sentence, subject, heard.asked)
    for group in (touched, sentence):
        values = values or [
            f.value
            for c in group
            if c in said and not c.question
            for f in _counts(c, subject, heard.asked, explicit=False)
            if _is_hers(f, c, heard, asked)
        ]
    highest = min(values, default=Decimal(0)) - (_out_of_order(sentence, after, subject) if subject.key == "bocas" else 0)
    if value is not None and value <= highest:  # only now, so the reader never sees a number she did not say
        return Refusal("antes desse número ela falou do fogão, e pode não caber nele", again, soft=True) if contradicted else None
    return Refusal(f"não encontrei esse número para {subject.label} no que ela disse", again)


def _only_asks_something_else(heard: Heard, last: int) -> bool:
    """Nothing she said later can take the number back: "Mas só uso 2 por vez", "As outras duas não acendem"."""
    rest = [c for c in _clauses(heard.message) if c.sentence > last]
    selling = {c.sentence for c in rest if _ABOUT_SELLING.search(c.words)}
    rest = [c for c in rest if not (c.sentence in selling and _JUST_TALKING.fullmatch(c.words))]
    return not heard.later and all(
        c.question
        and not _MAY_TAKE_IT_BACK.search(c.words)
        and not (_DOUBTS_IT.search(c.words) and not _ABOUT_SELLING.search(c.words))
        and not _faulty(c.words)
        for c in rest
    )


def _limited_before(heard: Heard, claim: _Clause) -> bool:
    """ "Só 2 acendem. Posso usar as 4…": what she said about the stove just before does not fit the number."""
    number = max((f.value for f in figures(claim.raw)), default=Decimal(0))
    for c in _clauses(heard.message):
        if c.sentence >= claim.sentence or catalog.mentioned(c.words) - {"bocas", "forno"}:
            continue
        told = _FEWER_WORK.search(c.words)
        fewer = (
            told
            and not _FOR_ONE_DISH.fullmatch(c.words)
            and not _THE_DISH_TAKES.fullmatch(c.words)
            and sum(_number_at([told[part]], 0)[0] for part in ("only", "has", "more", "work") if told[part]) < number
        )
        if fewer or _ONE_PART_ONLY.search(c.words) or _SOME_DO_NOT.search(c.words):
            return True
        words = _SHE_DENIES_A_FAULT.sub(" ", c.words)
        if _ABOUT_BURNERS.search(words) and (_faulty(words) or _NOT_ALL_BURNERS.search(words)):
            return True
    return False


def _faulty(words: str) -> bool:
    return bool(_FAULT.search(words) or _broken(words) or _poorly(words))


def _asked_for_limit(asked: str, subject: Subject) -> bool:
    """The agent asked what her kitchen has, and not what the recipe takes."""
    questions = [norm(m[1]) for m in _SENTENCES.finditer(asked) if "?" in m[2]]
    return any(subject.in_question(q) and _ASKS_LIMIT.search(q) and not _ASKS_DISH.search(q) for q in questions)


def _is_hers(figure: Figure, clause: _Clause, heard: Heard, asked: bool) -> bool:
    """False for "uso 3 bocas", "a receita usa 3", a pasted recipe, and a number inside a question of hers.

    After a question about the limit her number is the answer. Without one, only a sentence that clearly describes the kitchen counts.
    """
    if (
        figure.verb in _THE_RECIPE
        or "tinha" in figure.before
        or re.search(r"\b(trabalho (fora|o dia|ate)|moro a|daqui)\b", clause.words)
        or {"receita", "prato"} & set(figure.before)
        or (_OF_THE_DISH.search(clause.words) and not (asked and figure.verb == "tenho"))
    ):
        return False
    if asked and (figure.verb in _HER_VERBS or not clause.question):
        named = set(figure.before) - _ABOUT_THE_KITCHEN - _ABOUT_HOW_LONG - _HER_VERBS - set(_WORDS)
        if (
            figure.before[-1:] == ("de",) and figure.before[-2:-1] and figure.before[-2] in named
        ):  # "o escondidinho de 70 minutos"
            return False
        return not (figure.verb in ("usa", "usam", "faco", "precisa", "fica", "ficam", "vai") and named - {figure.verb})
    if "fogao" in figure.before or "fogaozinho" in figure.before:
        return figure.unit.startswith("boca") and figure.verb not in _DISH_VERBS and not _SOMEBODY_ELSES.search(clause.words)
    if figure.unit.startswith("boca") and not figure.verb and _THEY_WORK.search(clause.words):
        return not (_SOMEBODY_ELSES.search(clause.words) or re.search(r"\b(se|quando|la)\b", clause.words))
    if figure.verb in ("", "consigo") and _PER_SESSION.fullmatch(clause.words):
        return True
    if figure.verb in _HER_VERBS:
        return all(w in _ABOUT_THE_KITCHEN or w in _HER_VERBS or w in _WORDS or w[0].isdigit() for w in _since_the_verb(figure))
    return False


def _since_the_verb(figure: Figure) -> tuple[str, ...]:
    """From "tenho" to the number. What has the number may come before "tem", so there the whole clause counts."""
    if figure.verb in ("", "tem") or figure.verb not in figure.before:
        return figure.before
    last = len(figure.before) - 1 - figure.before[::-1].index(figure.verb)
    return figure.before[last + 1 :]


def _counts(clause: _Clause, subject: Subject, asked: str, explicit: bool) -> list[Figure]:
    """The numbers of the clause for this subject: with their own word ("4 bocas"), or bare ("4")."""
    found = figures(clause.raw)
    if subject.key == "bocas":
        if explicit:
            return [f for f in found if f.unit.startswith(("boca", "queimador"))]
        lights = _THAT_LIGHTS.search(clause.words)  # "tenho 4 que acendem"
        return [f for f in found if (_is_bare(f) or (f.unit == "que" and lights)) and f.value <= 10]
    found = [f for f in found if not _is_clock(f, clause)]
    if explicit:
        return [replace(f, value=_in_minutes(f)) for f in found if _is_time(f.unit)]
    in_hours = bool(_HOURS.search(asked)) and "minuto" not in norm(asked)
    bare = [f for f in found if _is_bare(f)]
    return [replace(f, value=f.value * 60, unit="") for f in bare] if in_hours else [f for f in bare if f.value >= 10]


def _is_clock(figure: Figure, clause: _Clause) -> bool:
    """ "Das 8 às 11 horas" and "até 14h" say when, not for how long."""
    before = figure.before[-1] if figure.before else ""
    span = _FROM_TO.search(" ".join(map(str, join_numbers(clause.words.split()))))  # also "de oito até onze horas"
    if before in ("as", "das", "pelas") or _TIME_OF_DAY.search(clause.words):
        return True
    if span and (span[2] == "as" or max(int(span[1]), int(span[3])) > 6):  # "de 2 a 3 horas" is a length
        return True
    if before == "de" and re.search(r"\bao? (meio dia|meia noite)\b", clause.words):
        return True
    return before in ("ate", "de", "depois") and figure.unit.startswith("h") and figure.value > 8


def _out_of_order(sentence: list[_Clause], after: list[_Clause], subject: Subject) -> Decimal:
    """Burners to take from the number she gave: "4 bocas, mas uma não funciona". Not in "só 3, uma queimou", which is already the rest."""
    if joined := next((m for c in sentence if (m := _JOINED_FAULT.search(c.words))), None):
        return next((f.value for f in figures(joined[1])), Decimal(1))
    for c in [*sentence, *after]:
        if _DOUBTS_THE_COOKING.fullmatch(c.words):
            continue
        told = [f for f in figures(c.raw) if not _is_time(f.unit)]
        working = _WORKING.search(c.words) and all(_is_bare(f) or f.unit.startswith("boca") for f in told)  # "mas só uso 3"
        fine = working or (not told and _YES.search(c.words) and not _negative(c.words))
        but = c.words.startswith(_BUT) and not c.question and (not fine if c in sentence or told else _has_a_catch(c, subject))
        faulty = _faulty(c.words)
        counted = working and told and not _negative(c.words)  # "3 funcionam" is already one of her numbers
        apart = c != sentence[0] and not counted and _told_apart(c, sentence)
        others = catalog.mentioned(c.words) - {subject.key} - ({"gas"} if apart or "vaza" in c.words else set())
        if not (but or faulty or apart) or others:
            continue
        rest = (
            re.search(r"\b(as|os) outr[oa]s\b|\ba outra (ta|esta)\b", c.words)
            or (_ALREADY_THE_REST.search(" ".join(o.words for o in sentence if o != c)))
            or (re.search(r"\bboas?\b", c.words) and len(figures(c.raw)) > 1)
        )
        if rest and not c.words.startswith(("mas", "so que", "porem")):
            return Decimal(0)
        return told[0].value if told else Decimal(1)
    return Decimal(0)


def _told_apart(clause: _Clause, sentence: list[_Clause]) -> bool:
    """ "Uma não dá chama", and not "uma grande e três pequenas", which adds up to all of them, nor "só 3, uma queimou"."""
    if not _ONE_OF_THEM.search(clause.words) or _is_time(next((f.unit for f in figures(clause.raw)), "")):
        return False
    parts = sum(f.value for f in figures(clause.raw))
    others = [f.value for c in sentence if c != clause for f in figures(c.raw)]
    if not others and _A_COUNT.fullmatch(clause.words):  # "tenho, 4" is the number itself, and "queimaram, 2" is not
        return not all(_YES_BY_ITSELF.fullmatch(c.words) for c in sentence if c != clause)
    return parts not in others


def _is_bare(figure: Figure) -> bool:
    return not figure.unit or figure.unit in _AFTER_A_BARE_NUMBER


def _is_time(unit: str) -> bool:
    return unit in ("h", "hora", "horas", "horinha", "horinhas", "min", "minuto", "minutos", "minutinho", "minutinhos")


def _in_minutes(figure: Figure) -> Decimal:
    return Decimal(round(figure.value * 60)) if figure.unit.startswith("h") else figure.value


def figures(text: str) -> list[Figure]:
    """Numbers with the word that follows them: ``1h30`` is 1.5 "h", ``3 ou 4 horas`` is 3 and 4 "horas"."""
    plain = re.sub(r"(?<!\d)1/2(?!\d)|½", " meia ", text)
    plain = re.sub(r"(\d)[.,](?=\d)", r"\1virgula", plain)
    words = re.findall(r"\d+virgula\d+|\d+|[a-z]+", norm(plain))
    found: list[tuple[Figure, bool]] = []
    verb, i = "", 0
    while i < len(words):
        value, after = _number_at(words, i)
        if value is None:
            if words[i] in _DISH_VERBS or words[i] in _HER_VERBS:
                wants = words[i] in ("tenho", "temos", "tem") and words[i + 1 : i + 2] == ["que"]
                verb = "precisa" if wants else words[i]
            i += 1
            continue
        unit = words[after] if after < len(words) else ""
        if unit in ("h", "hora", "horas"):
            extra, after = _minutes_after(words, after + 1)
            value += extra / 60
        elif unit and words[after + 1 : after + 3] in (["e", "meia"], ["e", "meio"]):
            value, after = value + Decimal("0.5"), after + 3
        joined = unit in ("ou", "a", "ate") and _number_at(words, after + 1)[0] is not None
        found.append((Figure(value, unit, verb, tuple(words[:i])), joined))
        i = max(after, i + 1)
    result: list[Figure] = []
    for figure, joined in reversed(found):
        result.append(replace(figure, unit=result[-1].unit) if joined and result else figure)
    return result[::-1]


def _number_at(words: list[str], i: int) -> tuple[Decimal | None, int]:
    """The number that starts at ``i`` and the place after it: ``cento e vinte``, ``1 e meia``, ``meio``."""
    if i >= len(words):
        return None, i
    word = words[i]
    if word in ("meio", "meia"):
        return Decimal("0.5"), i + 1
    if word[0].isdigit():
        value, i = Decimal(word.replace("virgula", ".")), i + 1
    elif word in _WORDS:
        value, previous, i = Decimal(_WORDS[word]), _WORDS[word], i + 1
        while words[i : i + 1] == ["e"] and i + 1 < len(words) and previous >= 20:
            part = _WORDS.get(words[i + 1])
            if not part or part >= (100 if previous >= 100 else 10):
                break
            value, previous, i = value + part, part, i + 2
    else:
        return None, i
    if words[i : i + 2] in (["e", "meia"], ["e", "meio"]):
        return value + Decimal("0.5"), i + 2
    return value, i


def _minutes_after(words: list[str], i: int) -> tuple[Decimal, int]:
    """What follows the hours: ``1h30``, ``2 horas e 40 minutos``, ``uma hora e meia``."""
    start = i + 1 if words[i : i + 1] == ["e"] else i
    minutes, after = _number_at(words, start)
    if minutes is None:
        return Decimal(0), i
    if minutes == Decimal("0.5"):
        return Decimal(30), after
    unit = words[after] if after < len(words) else ""
    if unit.startswith("min"):
        return minutes, after + 1
    if minutes < 60 and (not unit or unit in _AFTER_A_BARE_NUMBER):
        return minutes, after
    return Decimal(0), i


def _denied_later(heard: Heard, clauses: list[_Clause], subject: Subject, value: int | None) -> str:
    """What she wrote after the quote that says the opposite about the same subject."""
    if subject.has_number:
        return _lowered_later(heard, subject, value or 0)
    end = max((last for _, last in _places(clauses, heard.quote)), default=-1)
    for clause in [*clauses[end + 1 :], *(c for text in heard.later for c in _clauses(text))]:
        full = subject.key == "espaco_geladeira" and _NO_ROOM.search(clause.words)
        if subject.in_speech(clause.words) and (full or _negative(clause.words) or _broken(clause.words)):
            return clause.raw.strip()
    return ""


def _lowered_later(heard: Heard, subject: Subject, value: int) -> str:
    """A later message with a smaller number for the same limit: "falei errado, são só 2"."""
    for text in heard.later:
        corrects = bool(_CORRECTS.search(norm(text))) and not catalog.mentioned(norm(text)) - {subject.key}
        for clause in _clauses(text):
            told = [f for f in _counts(clause, subject, "", explicit=True) if f.verb in _HER_VERBS or corrects]
            if corrects:
                told += _counts(clause, subject, "", explicit=False)
            if not clause.question and any(f.value < value for f in told):
                return clause.raw.strip()
    return ""


def _told(clauses: list[_Clause]) -> str:
    """The clauses in one text. "Não é problema" at the end of a clause becomes "sem problema", as the end is lost in the join."""
    words = (_NO_PROBLEM.sub("sem problema", c.words) for c in clauses)
    return " ".join(_NONE_OF.sub(", ", w) for w in words)


def _negative(words: str) -> bool:
    return bool(_NEGATION.search(_HARMLESS.sub(" ", words)))


def _opens(clause: _Clause, after: list[_Clause]) -> bool:
    """The first clause of its sentence: a "mas" further on answers something she said in between."""
    return clause == next(c for c in after if c.sentence == clause.sentence)


def _has_a_catch(clause: _Clause, subject: Subject) -> bool:
    """A "mas" is a problem unless all of it is harmless or about another matter. No list of problems would be complete."""
    words = _HARMLESS.sub(" ", clause.words)
    if not words.startswith(_BUT) or clause.question or _ANOTHER_MATTER.search(words) or catalog.mentioned(words) - {subject.key}:
        return False
    if (
        subject.in_speech(words) and _YES.search(words) and not _ONLY_PARTLY.search(words)
    ):  # "a batedeira queimou, mas o forno tá bom"
        return False
    return any(w not in _PLAIN_BUT for w in words.split())


def _poorly(words: str) -> bool:
    return bool(_POORLY.search(_HOW_OFTEN.sub(" ", _HARMLESS.sub(" ", words))))


def _broken(words: str) -> bool:
    return bool(_BROKEN.search(_HARMLESS.sub(" ", words)))


# ------------------------------------------------------------- reading a message


def sentences(text: str) -> Iterator[re.Match]:
    """Each sentence, with the text in group 1 and what ends it in group 2."""
    return _SENTENCES.finditer(text)


def clauses(message: str) -> list[_Clause]:
    return _clauses(message)


def dozens(text: str) -> set[Decimal]:
    return _dozens(text)


def _clauses(message: str) -> list[_Clause]:
    found = []
    for number, match in enumerate(_SENTENCES.finditer(_THEN_WHAT.sub(". ", plain_speech(message)))):
        for part in _JOINTS.split(match[1]):
            if words := norm(part):
                found.append(_Clause(part, words, number, "?" in match[2]))
    return found


def _places(clauses: list[_Clause], quote: str) -> Iterator[tuple[int, int]]:
    """First and last clause of each place where the quote appears."""
    words = [(word, i) for i, clause in enumerate(clauses) for word in clause.words.split()]
    wanted = norm(plain_speech(quote)).split()
    if not wanted:  # an emoji alone
        return
    for start in range(len(words) - len(wanted) + 1):
        if [w for w, _ in words[start : start + len(wanted)]] == wanted:
            yield words[start][1], words[start + len(wanted) - 1][1]


def _around(clauses: list[_Clause], first: int, last: int) -> tuple[list[_Clause], list[_Clause], list[_Clause]]:
    """The clauses that the quote touches, their whole sentences, and the sentence that follows."""
    start, end = clauses[first].sentence, clauses[last].sentence
    sentence = [c for c in clauses if start <= c.sentence <= end]
    following = next((c.sentence for c in clauses if c.sentence > end), None)
    return clauses[first : last + 1], sentence, [c for c in clauses if c.sentence == following]


def _names(subject: Subject, clauses: list[_Clause], first: int, last: int, sentence: list[_Clause]) -> bool:
    """She names the subject in the quoted clauses, or around them when they name nothing else."""
    touched = clauses[first : last + 1]
    if any(subject.in_speech(c.words) for c in touched):
        return True
    if any(catalog.mentioned(c.words) for c in touched):
        return False
    before = [c for c in clauses if c.sentence == sentence[0].sentence - 1]
    return any(subject.in_speech(c.words) for c in [*sentence, *before])


def _governing(clauses: list[_Clause], first: int) -> list[str]:
    """In "não tenho forno, batedeira", the verb that rules "batedeira" is in an earlier clause."""
    if _YES.search(clauses[first].words) or _negative(clauses[first].words):
        return []
    for clause in reversed(clauses[:first]):
        if clause.sentence != clauses[first].sentence:
            break
        if _YES.search(clause.words) or _negative(clause.words):
            return [clause.words]
    return []


def _key_words(name: str) -> list[str]:
    return [w for w in norm(name).split() if len(w) > 2]


def _stems(text: str) -> set[str]:
    """Words long enough to mean something, cut so that "gratinar" meets "gratino"."""
    return {w[:5].rstrip("s") for w in norm(text).split() if len(w) > 3} - _COMMON


def _singular(word: str) -> str:
    return word.rstrip("s")


def _written(value: Decimal) -> str:
    return format(value.normalize(), "f").replace(".", ",")


def number_word(word: str) -> int | None:
    return int(word) if word.isdigit() else _WORDS.get(word)


# ------------------------------------------------------------------- after cooking

_NOT_YET = re.compile(
    r"\b(acho|talvez|nao sei|sei la|sera que|deve|devem|(vai|vao) (render|dar|sair|levar|demorar)|renderia|daria|e se|se eu"
    r"|ainda nao (fiz|cozinhei|preparei))\b"
)
_EACH = re.compile(r"\b(cada (receita|leva|uma|vez|fornada)|por (receita|leva|fornada))\b")
_YIELD_TALK = re.compile(r"\brend\w+|\bporc(ao|oes)\b")


def yielded(heard: Heard, value: int, dish: str, others: list[str], batches: int = 1) -> Refusal | None:
    """The total that she got of this dish: cooked, not guessed, and not corrected afterwards."""
    if refusal := _about_cooking(heard, dish, others):
        return refusal
    said = numbers(heard.message) | _dozens(heard.message)
    if batches > 1 and _EACH.search(norm(heard.message)):
        if value % batches == 0 and value // batches in said:
            return None
        return Refusal(f"ela contou o rendimento de cada leva, e são {batches}", "envie o total das levas")
    for text in heard.later:
        words = norm(text)
        if not _YIELD_TALK.search(words) or money_in(text) or "?" in text or (_stems_of(others) & _stems(text)):
            continue
        if (newer := numbers(text) | _dozens(text)) and value not in newer:
            return Refusal(f"depois disso ela disse “{text.strip()}”", "vale o último número dela")
    return None if value in _dozens(heard.message) else said_number(heard, value)


def took(heard: Heard, minutes: int, dish: str, others: list[str]) -> Refusal | None:
    """The time she spent. "3 horas" is 180 minutes, and never 3."""
    if refusal := _about_cooking(heard, dish, others):
        return refusal
    times = {_in_minutes(f) for f in figures(heard.message) if _is_time(f.unit)}
    if not times:
        return said_number(heard, minutes)
    if minutes in times:
        return None
    return Refusal(f"ela não disse {minutes} minutos", "converta o tempo que ela falou para minutos, ou pergunte de novo")


def _about_cooking(heard: Heard, dish: str, others: list[str]) -> Refusal | None:
    clauses = _clauses(heard.message)
    for first, last in _places(clauses, heard.quote):
        _, sentence, _ = _around(clauses, first, last)
        if _NOT_YET.search(" ".join(c.words for c in sentence).replace("mais ou menos", "")):
            return Refusal(
                "isso é um palpite, não o que aconteceu", "se ela já fez, peça o número certo; se não fez, espere ela fazer"
            )
    said = _stems(heard.message)
    if said & (_stems_of(others) - _stems(dish)) and not said & (_stems(dish) - _stems_of(others)):
        return Refusal(f"ela falou de outro prato, não de {dish}", "guarde no prato que ela citou, ou pergunte qual foi")
    return None


_WENT_SHOPPING = re.compile(r"\b(comprei|compramos|trouxe|trouxemos|fui (no|ao) mercado|voltei do mercado|fiz (a|as) compras?)\b")
_FOUND_AT_HOME = re.compile(
    r"\b(nao (comprei|compramos|fui|trouxe|fiz)|ainda nao|(achei|tinha|sobrou|encontrei) .*\b(aqui|em casa|armario|geladeira|freezer|despensa)"
    r"|(achei|encontrei) mais|ja tinha)\b"
)


def did_not_buy(heard: Heard) -> bool:
    """Her last words on the matter say that this came from home and not from the market."""
    for text in reversed((heard.message, *heard.later)):
        words = norm(text)
        if _FOUND_AT_HOME.search(words):
            return True
        if _WENT_SHOPPING.search(words):
            return False
    return False


def _stems_of(names: list[str]) -> set[str]:
    return set().union(*(_stems(name) for name in names))


def _dozens(text: str) -> set[Decimal]:
    """ "Uma dúzia" is 12, "meia dúzia" 6, "duas dúzias e meia" 30."""
    found = set()
    for count, half in re.findall(r"(?:\b(\w+) )?\bduzias?\b( e meia)?", norm(text)):
        many = Decimal("0.5") if count == "meia" else Decimal(number_word(count) or 1)
        found.add(12 * many + (6 if half else 0))
    return found
