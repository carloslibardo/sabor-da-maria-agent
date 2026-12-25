"""What a recipe can demand from the cook: equipment, techniques and the five operational facts."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .text import norm


@dataclass(frozen=True)
class Requirement:
    key: str
    kind: str
    label: str
    question: str
    pattern: str = ""  # how a recipe reveals it
    speech: str = ""  # how she talks about it, when that differs from a recipe


@dataclass(frozen=True)
class Subject:
    """What a confirmation is about, and the words that name it."""

    key: str
    label: str
    speech: str
    question: str
    has_number: bool = False
    technique: bool = False

    def in_speech(self, words: str) -> bool:
        return bool(re.search(rf"\b(?:{self.speech})\b", words))

    def in_question(self, words: str) -> bool:
        return bool(re.search(rf"\b(?:{self.question})\b", words))


def _equipment(key: str, label: str, pattern: str, question: str = "", speech: str = "") -> Requirement:
    return Requirement(key, "equipment", label, question or f"Você tem {label} funcionando?", pattern, speech)


def _technique(key: str, label: str, pattern: str, question: str, speech: str = "") -> Requirement:
    return Requirement(key, "technique", label, question, pattern, speech)


CATALOG = [
    _equipment(
        "forno",
        "forno",
        r"forno|ass(e|ar|ado|ada|ados|adas|ando)|gratin\w+|assadeira|refratario",
        "Você tem forno que funcione bem?",
        r"forn(o|os|inho)",
    ),
    _equipment("air_fryer", "air fryer", r"air ?fryer|fritadeira (eletrica|sem oleo)"),
    _equipment("panela_de_pressao", "panela de pressão", r"pressao", "Você tem panela de pressão e se sente tranquila usando?"),
    _equipment("liquidificador", "liquidificador", r"liquidificador|liquidifique"),
    _equipment("batedeira", "batedeira", r"batedeira"),
    _equipment("mixer", "mixer", r"mixer"),
    _equipment("processador", "processador de alimentos", r"processador"),
    _equipment("micro_ondas", "micro-ondas", r"micro ?ondas"),
    _equipment(
        "freezer",
        "freezer ou congelador com espaço",
        r"(?:lev\w+|coloc\w+|coloqu\w+|deix\w+|volt\w+|ponha|us[ea]r?)(?: \w+){0,4} (?:freezer|congelador)|congel(?:e|ar) por(?: (?!mes|dias?\b|semana)\w+){0,4} (?:\d+ ?)?(?:h|horas?|min|minutos?)",
        speech=r"freezer|congelador",
    ),
    _equipment("churrasqueira", "churrasqueira ou grelha", r"churrasqueira|grelha"),
    _equipment(  # "confira o frango com um termômetro" is advice; a syrup needs one
        "termometro",
        "termômetro de cozinha",
        r"(?:calda|chocolate|acucar|oleo)(?: \w+){0,12} termometro|termometro(?: \w+){0,12} (?:calda|chocolate|acucar|oleo)",
        speech=r"termometro",
    ),
    _technique(
        "massa_fresca",
        "massa fresca",
        r"massa fresca|cilindro|abra a massa",
        "Você já fez massa fresca em casa?",
        r"massas? (?:fresca|caseira|de (?:macarrao|lasanha|pastel))s?|macarrao (?:caseiro|fresco|em casa)|cilindro|abr\w+ (?:a )?massa",
    ),
    _technique(
        "massa_de_pao",
        "massa que cresce",
        r"sov(e|ar|ando)|fermento biologico|deixe crescer",
        "Você já fez massa que precisa sovar e crescer, como pão?",
        r"sov\w+|fermento biologico|pao(?! (?:na chapa|de queijo|de forma|de alho|frances))|paes|massas? (?:de (?:pao|pizza)|que cresce\w*)",
    ),
    _technique(
        "molho_bechamel", "molho branco (bechamel)", r"bechamel|molho branco|roux", "Você já fez molho branco sem empelotar?"
    ),
    _technique(
        "ponto_da_carne",
        "ponto da carne",
        r"sel(e|ar) (a|as|os|o) (carnes?|bifes?|files?)|carne ao ponto|mal passad\w+|ponto da carne|sirva ao ponto",
        "Você se sente segura para acertar o ponto da carne?",
        r"ponto d[aeo] (?:carne|bife|file)\w*|ao ponto|mal passad\w+|(?:carne|bife|file)s? (?:\w+ ){0,3}ponto|sel\w+ (?:[ao]s? )?(?:carne|bife|file)\w*",
    ),
    _technique(
        "fritura_imersao",
        "fritura em bastante óleo",
        r"imersao|(bastante|muito) oleo|oleo (bem )?quente",
        "Você costuma fritar em bastante óleo? Tudo bem fazer isso na sua cozinha?",
        r"frit\w+|oleo",
    ),
    _technique("empanar", "empanar", r"empan\w+|farinha de rosca", "Você já empanou, passando no ovo e na farinha?"),
    _technique("claras_em_neve", "claras em neve", r"claras? em neve|em neve", "Você já bateu claras em neve?"),
    _technique("caramelo", "caramelo", r"caramel\w+|calda de acucar", "Você já fez caramelo ou calda de açúcar?"),
    _technique("banho_maria", "banho-maria", r"banho maria", "Você já cozinhou em banho-maria?"),
    _technique(
        "temperagem", "temperagem de chocolate", r"temperagem|tempere o chocolate", "Você já temperou chocolate para casquinha?"
    ),
    _technique("desossar", "desossar", r"desoss(?:e|ar|ando)", "Você sabe desossar, ou compraria já desossado?", r"desoss\w+"),
    _technique("rocambole", "enrolar rocambole", r"rocambole", "Você já enrolou rocambole sem quebrar a massa?"),
    _technique("flambar", "flambar", r"flamb\w+", "Você já flambou um prato? Tem segurança para isso?"),
]

OPERATIONAL = {
    r.key: r
    for r in [
        Requirement(
            "bocas",
            "operational",
            "bocas do fogão",
            "Quantas bocas do fogão você pode usar ao mesmo tempo?",
            speech=r"bocas?|fogao|fogaozinho|queimador(es)?",
        ),
        Requirement(
            "gas",
            "operational",
            "gás",
            "O gás dá conta de cozinhar mais do que hoje?",
            speech=r"(?<!\ba )(?<!fogao de )gas|botij\w+|encanado",
        ),
        Requirement(
            "energia",
            "operational",
            "energia",
            "A energia aguenta os aparelhos ligados sem cair?",
            speech=r"energia|luz|disjuntor|tomadas?",
        ),
        Requirement(
            "espaco_geladeira",
            "operational",
            "espaço na geladeira",
            "Sobra espaço na geladeira para guardar as porções?",
            speech=r"espaco(?! n[oa] (?:forno|fogao|bancada|mesa|freezer))"
            r"|(?:cabe\w*|sobra\w*|vazi[oa]|lugar)(?: \w+){0,4} geladeira"
            r"|geladeira(?: \w+){0,4} (?:cabe\w*|sobra\w*|vazi[oa]|lugar|chei[oa]|lotad[oa]|encheu)",
        ),
        Requirement(
            "tempo_por_sessao",
            "operational",
            "tempo por sessão",
            "Quantos minutos você tem para cozinhar de cada vez?",
            speech=r"\d*(min|minutos?|h|horas?)|\d+h\d+|tempo",
        ),
    ]
}
WITH_VALUE = ("bocas", "tempo_por_sessao")
PER_MENU = ("gas", "espaco_geladeira")  # enough for one dish does not mean enough for three
FRESH_DAYS = 7  # and enough last week does not mean enough today: the gas runs out and the fridge fills up
_EVERYDAY_NAMES = {"geladeira": "espaco_geladeira", "espaco": "espaco_geladeira", "tempo": "tempo_por_sessao", "fogao": "bocas"}

BASICS = "fogão, panelas comuns, frigideira, faca, tábua, tigelas e colheres"
_BASIC = re.compile(
    r"\b(fogao|panela|frigideira|faca|tabua|tigela|bowl|colher|garfo|prato|concha|escumadeira|espatula|ralador|peneira|boca|chaleira|leiteira"
    r"|tampa|escorredor|pote|marmita|papel)s?\b"
)
# What a person who sells home cooking does every day. A technique made only of these words is not a question.
_EVERYDAY = re.compile(
    r"(?:refog|cozinh|cozid|desfi|dour|marin|temper|pic|cort|mistur|ferv|mont|amass|descasc|escorr|grelh|salte|junt|engross)\w*|pure|ensopado"
    r"|molho|de|do|da|em|com|e|o|a|no|na|para|frango|carne|moida|batatas?|arroz|feijao|legumes?|cebola|alho|tomates?|panela|frigideira|fogo|baixo|creme|leite|sem|deixar|nao|talh\w+|acrescent\w+|final|fim|senao|finaliz\w*"
)
_BY_KEY = {r.key: r for r in CATALOG} | OPERATIONAL
_BY_LABEL = {norm(r.label): r for r in _BY_KEY.values()}


# "não vai ao forno" needs no oven, while "não abra o forno" does
_NOT_USED = r"\b(?:nao (?:vai|precisa|usa|uso|leva)|sem)(?: (?:ao?|o|de|do|da|no|na|um|uma|ir|levar|usar|precisar))* "


_REPLACEABLE = ("micro_ondas", "batedeira", "mixer", "processador", "termometro")
_OR_BEFORE = re.compile(r"\bou (?:(?:o|a|no|na|um|uma|com|em|de|do|da|use) ){0,2}$")
_REHEATING = re.compile(r"\bpara (?:reaquecer|esquentar)(?: (?:use|no|na|o|a|ao|leve|basta|ou|forno)){0,5} $")


def detect(text: str) -> list[Requirement]:
    """Requirements that the preparation text reveals, even when the model did not list them."""
    plain = norm(text)
    return [r for r in CATALOG if _required(r, re.sub(rf"{_NOT_USED}(?:{r.pattern})\b", " ", plain))]


def _required(item: Requirement, plain: str) -> bool:
    """At least one mention that is part of the dish, and not a way to reheat it or a tool with an alternative beside it."""
    for match in re.finditer(rf"\b(?:{item.pattern})\b", plain):
        before, after = plain[: match.start()], plain[match.end() :]
        replaceable = item.key in _REPLACEABLE and (_OR_BEFORE.search(before) or _another_way(after))
        if not replaceable and not _REHEATING.search(before):
            return True
    return False


def _another_way(after: str) -> bool:
    """ "ou bata à mão" replaces the tool. In "processador ou mixer" the first one stays, so the question is still asked."""
    other = re.match(r" ou (?:(?:o|a|no|na|um|uma|com|em|de|do|da|use) ){0,2}", after)
    tools = "|".join(item.pattern for item in CATALOG if item.key in _REPLACEABLE)
    return bool(other) and not re.match(rf"(?:{tools})\b", after[other.end() :])


def resolve(name: str, kind: str = "equipment") -> Requirement:
    """Catalogue entry for a name or key. An unknown name becomes a requirement of its own."""
    key = norm(name).replace(" ", "_")
    key = _EVERYDAY_NAMES.get(key, key)
    if key in _BY_KEY or norm(name) in _BY_LABEL:
        return _BY_KEY.get(key) or _BY_LABEL[norm(name)]
    named = detect(name) or [r for r in CATALOG if r.speech and re.search(rf"\b(?:{r.speech})\b", norm(name))]
    known = next((r for r in named if r.kind == kind), None) or next(iter(named), None)
    if known:
        return known
    question = (
        f"Você tem {name.strip().lower()}?" if kind == "equipment" else f"Você já fez {name.strip().lower()} e se sente segura?"
    )
    return Requirement(key, kind, name.strip().lower(), question)


def declared(equipment: list[str], techniques: list[str], text: str) -> dict[str, dict]:
    """Union of what the model listed and what the text shows, without the basic tools every kitchen has.

    In the order she is asked: the known tools, then the techniques, then the other tools. A rolling pin has a way around it, and
    never having made fresh pasta changes the whole dish.
    """
    found: dict[str, dict] = {}
    listed = [(resolve(n, "equipment"), n) for n in equipment] + [(resolve(n, "technique"), n) for n in techniques]
    for item, name in listed:
        everyday = _BASIC.search(norm(name)) or (
            item.kind == "technique" and all(_EVERYDAY.fullmatch(word) for word in norm(name).split())
        )
        if item.key in _BY_KEY or not everyday:
            found[item.key] = _entry(item, "declared")
    for item in detect(text):
        found.setdefault(item.key, _entry(item, "detected"))
    minor = {k: (v["kind"] == "technique") + 2 * (v["kind"] == "equipment" and k not in _BY_KEY) for k, v in found.items()}
    return {k: found[k] for k in sorted(found, key=minor.get) if k not in OPERATIONAL}


def _entry(item: Requirement, origin: str) -> dict:
    return {"kind": item.kind, "label": item.label, "question": item.question, "origin": origin}


def is_known(key: str) -> bool:
    return key in _BY_KEY


def subject(key: str, label: str) -> Subject:
    """The words that name a fact. A requirement outside the catalogue is named by the words of its label."""
    item = _BY_KEY.get(key)
    if item is None:
        words = "|".join(re.escape(w) for w in norm(label).split() if len(w) > 3) or re.escape(norm(label))
        return Subject(key, label, words, words)
    speech = item.speech or item.pattern
    extra = [item.pattern] if item.pattern else []
    extra += ["geladeira"] if key == "espaco_geladeira" else []
    return Subject(key, item.label, speech, "|".join([speech, *extra]), key in WITH_VALUE, item.kind == "technique")


def asking(key: str, label: str) -> str:
    """The plain question that a fact answers."""
    item = _BY_KEY.get(key)
    return item.question if item else f"Você tem {label}?"


def mentioned(words: str) -> set[str]:
    """Catalogue facts that a piece of her message names. "Ao mesmo tempo" is about the burners, and not about how long she can cook."""
    words = words.replace("ao mesmo tempo", " ")
    return {key for key, item in _SUBJECTS.items() if item.in_speech(words)}


_SUBJECTS = {key: subject(key, item.label) for key, item in _BY_KEY.items()}
