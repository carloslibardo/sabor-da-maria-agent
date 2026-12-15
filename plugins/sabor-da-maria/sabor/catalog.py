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
    pattern: str = ""


def _equipment(key: str, label: str, pattern: str, question: str = "") -> Requirement:
    return Requirement(key, "equipment", label, question or f"Você tem {label} funcionando?", pattern)


def _technique(key: str, label: str, pattern: str, question: str) -> Requirement:
    return Requirement(key, "technique", label, question, pattern)


CATALOG = [
    _equipment(
        "forno",
        "forno",
        r"forno|ass(e|ar|ado|ada|ados|adas|ando)|gratin\w+|assadeira|refratario",
        "Você tem forno que funcione bem?",
    ),
    _equipment("air_fryer", "air fryer", r"air ?fryer|fritadeira (eletrica|sem oleo)"),
    _equipment("panela_de_pressao", "panela de pressão", r"pressao", "Você tem panela de pressão e se sente tranquila usando?"),
    _equipment("liquidificador", "liquidificador", r"liquidificador|liquidifique"),
    _equipment("batedeira", "batedeira", r"batedeira"),
    _equipment("mixer", "mixer", r"mixer"),
    _equipment("processador", "processador de alimentos", r"processador"),
    _equipment("micro_ondas", "micro-ondas", r"micro ?ondas"),
    _equipment("freezer", "freezer ou congelador com espaço", r"freezer|congel\w+"),
    _equipment("churrasqueira", "churrasqueira ou grelha", r"churrasqueira|grelha"),
    _equipment("termometro", "termômetro de cozinha", r"termometro"),
    _technique("massa_fresca", "massa fresca", r"massa fresca|cilindro|abra a massa", "Você já fez massa fresca em casa?"),
    _technique(
        "massa_de_pao",
        "massa que cresce",
        r"sov(e|ar|ando)|fermento biologico|deixe crescer",
        "Você já fez massa que precisa sovar e crescer, como pão?",
    ),
    _technique(
        "molho_bechamel", "molho branco (bechamel)", r"bechamel|molho branco|roux", "Você já fez molho branco sem empelotar?"
    ),
    _technique(
        "ponto_da_carne",
        "ponto da carne",
        r"sel(e|ar) (a|as|os|o) (carnes?|bifes?|files?)|carne ao ponto|mal passad\w+|ponto da carne|sirva ao ponto",
        "Você se sente segura para acertar o ponto da carne?",
    ),
    _technique(
        "fritura_imersao",
        "fritura em bastante óleo",
        r"imersao|(bastante|muito) oleo|oleo (bem )?quente",
        "Você costuma fritar em bastante óleo? Tudo bem fazer isso na sua cozinha?",
    ),
    _technique("empanar", "empanar", r"empan\w+|farinha de rosca", "Você já empanou, passando no ovo e na farinha?"),
    _technique("claras_em_neve", "claras em neve", r"claras? em neve|em neve", "Você já bateu claras em neve?"),
    _technique("caramelo", "caramelo", r"caramel\w+|calda de acucar", "Você já fez caramelo ou calda de açúcar?"),
    _technique("banho_maria", "banho-maria", r"banho maria", "Você já cozinhou em banho-maria?"),
    _technique(
        "temperagem", "temperagem de chocolate", r"temperagem|tempere o chocolate", "Você já temperou chocolate para casquinha?"
    ),
    _technique("desossar", "desossar", r"desoss\w+", "Você sabe desossar, ou compraria já desossado?"),
    _technique("rocambole", "enrolar rocambole", r"rocambole", "Você já enrolou rocambole sem quebrar a massa?"),
    _technique("flambar", "flambar", r"flamb\w+", "Você já flambou um prato? Tem segurança para isso?"),
]

OPERATIONAL = {
    r.key: r
    for r in [
        Requirement("bocas", "operational", "bocas do fogão", "Quantas bocas do fogão você pode usar ao mesmo tempo?"),
        Requirement("gas", "operational", "gás", "O gás dá conta de cozinhar mais do que hoje?"),
        Requirement("energia", "operational", "energia", "A energia aguenta os aparelhos ligados sem cair?"),
        Requirement(
            "espaco_geladeira", "operational", "espaço na geladeira", "Sobra espaço na geladeira para guardar as porções?"
        ),
        Requirement("tempo_por_sessao", "operational", "tempo por sessão", "Quantos minutos você tem para cozinhar de cada vez?"),
    ]
}
WITH_VALUE = ("bocas", "tempo_por_sessao")

BASICS = "fogão, panelas comuns, frigideira, faca, tábua, tigelas e colheres"
_BASIC = re.compile(
    r"\b(fogao|panela|frigideira|faca|tabua|tigela|bowl|colher|garfo|prato|concha|escumadeira|espatula|ralador|peneira|boca)s?\b"
)
_BY_KEY = {r.key: r for r in CATALOG} | OPERATIONAL
_BY_LABEL = {norm(r.label): r for r in _BY_KEY.values()}


def detect(text: str) -> list[Requirement]:
    """Requirements that the preparation text reveals, even when the model did not list them."""
    plain = norm(text)
    return [r for r in CATALOG if re.search(rf"\b(?:{r.pattern})\b", plain)]


def resolve(name: str, kind: str = "equipment") -> Requirement:
    """Catalogue entry for a name or key. An unknown name becomes a requirement of its own."""
    key = norm(name).replace(" ", "_")
    if key in _BY_KEY or norm(name) in _BY_LABEL:
        return _BY_KEY.get(key) or _BY_LABEL[norm(name)]
    known = next((r for r in detect(name) if r.kind == kind), None) or next(iter(detect(name)), None)
    if known:
        return known
    question = (
        f"Você tem {name.strip().lower()}?" if kind == "equipment" else f"Você já fez {name.strip().lower()} e se sente segura?"
    )
    return Requirement(key, kind, name.strip().lower(), question)


def declared(equipment: list[str], techniques: list[str], text: str) -> dict[str, dict]:
    """Union of what the model listed and what the text shows, without the basic tools every kitchen has."""
    found: dict[str, dict] = {}
    listed = [(resolve(n, "equipment"), n) for n in equipment] + [(resolve(n, "technique"), n) for n in techniques]
    for item, name in listed:
        if item.key in _BY_KEY or not _BASIC.search(norm(name)):
            found[item.key] = _entry(item, "declared")
    for item in detect(text):
        found.setdefault(item.key, _entry(item, "detected"))
    return {k: v for k, v in found.items() if k not in OPERATIONAL}


def _entry(item: Requirement, origin: str) -> dict:
    return {"kind": item.kind, "label": item.label, "question": item.question, "origin": origin}
