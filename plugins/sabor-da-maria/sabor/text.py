"""Text helpers: normalisation, numbers, money and quantities in Brazilian format."""

from __future__ import annotations

import re
import unicodedata
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")

_NUMBER = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?"
_MONEY = re.compile(
    rf"({_NUMBER})\s*(?:reais|real)\s+e\s+(\d{{1,2}})\s+centavos|R\$\s*({_NUMBER})|({_NUMBER})\s*(?:reais|real)\b", re.IGNORECASE
)
# "R$ 65,00 e 10 centavos" is one amount, R$ 65,10. In "R$ 5,00 e 50 centavos é a tampa" the cents are the price of something else
_CENTS_APART = re.compile(
    r"(?:R\$\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:,00)?(?:\s*(?:reais|real))?|(?<![\d.,])(\d{1,3}(?:\.\d{3})+|\d+),00\s*(?:reais|real))"
    r"\s+e\s+(\d{1,2})\s+centavos?\b"
    r"(?!\s+(?:(?:é|são)\s|(?:pel[ao]s?|[ao]s?)\s(?!\s*(?:lucro|sobra|custo|porção|prato|unidade|pote|marmita|menos|mais|pacote|caixa"
    r"|caixinha|quilo|kg|litro|lata|dúzia|garrafa|bandeja|saco|maço|peça)\b)"
    r"|d[aeo]s?\s(?!\s*(?:lucro|sobra|custo|orçamento|dinheiro|porção|prato|unidade|marmita|folga|troco|seus?|suas?)\b)))",
    re.IGNORECASE,
)
# "de R$ 7,90 a 25": the second end of a range has no currency
_RANGE_END = re.compile(
    r"R\$\s*[\d.,]*\d\s*(?:a|até|-|–)\s*(\d+(?:,\d{1,2})?)(?=\s*(?:[.;!?)]|,\s|$))", re.IGNORECASE | re.MULTILINE
)
_UNITS = r"(?:kwh|kg|g|mg|l|ml|litros?|quilos?|gramas?|min|minutos?|h|horas?|cm|x[íi]caras?|colher(?:es)?)\b"
_CENTS = re.compile(rf"(?<![\d.,/])(\d{{1,3}}(?:\.\d{{3}})*,\d{{2}})(?![\d,]|\s*%|\s*{_UNITS})", re.IGNORECASE)
_PRICED = re.compile(
    r"\b(?:(?:cust\w+|cobr\w+|preço|lucro|receb\w+|ganh\w+|sai|sair)|vend\w+(?:\s+\w+)?\s+(?:por|a))"  # "vender 20" counts portions
    r"(?:\s+(?:por|a|de|em|é|fica|ser|uns|até|mínimo)){0,3}"
    r"(?:\s*:\s*|\s+)(\d+(?:,\d{1,2})?)(?=\s*(?:[.;!?)]|,\s|$|por\b|cada\b|e\b|no\b|na\b))",
    re.IGNORECASE,
)
_VULGAR = {"½": "1/2", "¼": "1/4", "¾": "3/4", "⅓": "1/3", "⅔": "2/3", "⅛": "1/8"}
_QUANTITY = re.compile(rf"(\d+)\s*(?:e\s+)?(\d+)/(\d+)|(\d+)/(\d+)|({_NUMBER})")


def norm(text: str) -> str:
    """Lower case, no accents, words separated by one space."""
    plain = text or ""
    if not plain.isascii():  # plain letters have no accent to take out, and a long text is read many times
        plain = "".join(c for c in unicodedata.normalize("NFKD", plain) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", plain.casefold()).split())


def spoken(text: str) -> str:
    """Her message with the thumbs read as words, since on a phone they are the whole answer."""
    for symbols, word in (("👍👌✅🆗", " sim "), ("👎❌🚫", " não ")):
        text = re.sub(f"[{symbols}]", word, text)
    return text


_CHAT = [  # how she types on the phone, spelled out, so that the rules read one form
    (r"\bs+i+m+\b|\b(ss|aham|uhum|arram)\b", "sim"),
    (r"\bvamo\b", "vamos"),
    (r"\bs(o|ó|oh) q\b|\bsoh que\b", "só que"),
    (r"\bq\b", "que"),
    (
        r"\bnum(?= (esquent|acend|funcion|peg|prest|t[aá]\b|est[aá]|tenho|tem\b|sei|d[aá]\b|cab|consig|sobr|aguent|vai|cai))",
        "não",
    ),
    # "mais" for "mas": only before what a problem starts with, never in "mais de", "mais barato" or "mais tempo"
    (r"(?<=\w )mais\b(?= (demora|[eé] |num\b|n[aã]o\b|s[oó]\b|t[aá]\b|est[aá]\b|queima|falha|esquenta|uma (n[aã]o|num)))", "mas"),
]


def plain_speech(text: str) -> str:
    """Her words with the usual chat spellings written out: "tenho mais num esquenta" is "tenho mas não esquenta"."""
    for pattern, word in _CHAT:
        text = re.sub(pattern, word, text, flags=re.IGNORECASE)
    return text


def spaced(text: str) -> str:
    """``norm`` with the number apart from its unit, since people and pages write both ``500g`` and ``500 g``."""
    return re.sub(r"(?<=\d)(?=[a-z])|(?<=[a-z])(?=\d)", " ", norm(text))


def contains(text: str, fragment: str) -> bool:
    """True when the words of ``fragment`` appear together in ``text``."""
    wanted = spaced(fragment)
    return bool(wanted) and f" {wanted} " in f" {spaced(text)} "


def parse_decimal(value: object) -> Decimal:
    """Read a number written as ``24.9``, ``24,90`` or ``1.234,50``."""
    raw = str(value).strip().replace("R$", "").strip()
    if "," in raw:
        raw = raw.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", raw) and isinstance(value, str):
        raw = raw.replace(".", "")
    try:
        number = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError(f"número inválido: {value!r}") from exc
    if not number.is_finite():
        raise ValueError(f"número inválido: {value!r}")
    return number


def cents_joined(text: str) -> str:
    """The amounts with the cents told apart, written as one: "R$ 65,00 e 10 centavos" is "R$ 65,10"."""
    return _CENTS_APART.sub(lambda m: f"R$ {m[1] or m[2]},{m[3]:0>2}", text or "")


def money_in(text: str) -> set[Decimal]:
    """Every amount in reais written in ``text``."""
    found = set()
    for reais, cents, sign, word in _MONEY.findall(cents_joined(text)):
        amount = parse_decimal(reais or sign or word) + Decimal(cents or 0) / 100
        found.add(amount.quantize(CENT, ROUND_HALF_UP))
    return found


def loose_amounts(text: str) -> set[Decimal]:
    """Amounts written without the currency: ``12,50`` on its own, or a whole number right after "custa" or "cobrar"."""
    text = cents_joined(text)
    found = _CENTS.findall(text) + _PRICED.findall(text) + _RANGE_END.findall(text)
    return {parse_decimal(number).quantize(CENT, ROUND_HALF_UP) for number in found}


def numbers_in(text: str) -> list[Decimal]:
    """Quantities in a recipe line, with fractions such as ``1 e 1/2`` or ``½``."""
    for symbol, fraction in _VULGAR.items():
        text = text.replace(symbol, f" {fraction}")
    found = []
    for whole, num, den, num2, den2, plain in _QUANTITY.findall(text):
        if plain:
            found.append(parse_decimal(plain))
            continue
        top, bottom = Decimal(num or num2), Decimal(den or den2)
        if bottom:
            found.append(Decimal(whole or 0) + top / bottom)
    return found


def brl(value: Decimal) -> str:
    amount = value.quantize(CENT, ROUND_HALF_UP)
    digits = f"{abs(amount):,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"{'-' if amount < 0 else ''}R$ {digits}"


def percent(share: Decimal) -> str:
    return f"{(share * 100).quantize(Decimal('1'), ROUND_HALF_UP)}%"


def qty(value: Decimal, unit: str) -> str:
    """Quantity as a cook reads it: ``1,5 kg``, ``300 g``, ``2 un``."""
    if unit in ("g", "ml") and value >= 1000:
        value, unit = value / 1000, {"g": "kg", "ml": "L"}[unit]
    places = Decimal("0.01") if unit in ("kg", "L", "un") else Decimal("0.1")
    number = format(value.quantize(places, ROUND_HALF_UP).normalize(), "f")
    return f"{number.replace('.', ',')} {unit}"
