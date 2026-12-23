"""What people say about the agent itself, and not about the kitchen.

It has two readers. The agent reads her requests in every conversation, in her own words, and they only change how it talks: no rule, amount or
acceptance looks here. A person reads the log, and decides what becomes a test or a change in the code.
"""

from __future__ import annotations

import re

from .checks import SaborError
from .store import now
from .text import norm, plain_speech

LOG, SAVED, COUNT = "feedback.jsonl", "feedback", "feedback_count"
KEPT = 5  # of each kind in the context of every message, so the oldest leaves
WORDS = 160  # of each one
PASTED = 600  # a message longer than this is a recipe or a page, where orders may be hidden
NOTICE = (
    "Ela pode ter reclamado do atendimento agora. Se reclamou, antes de perguntar, veja neste estado o que ela já contou, e corrija o que faltou guardar. "
    "Se ela pediu outro jeito de atender, guarde com agent_feedback."
)

_TOLD = r"(falei|disse|respondi|contei|expliquei|informei)"
_MANNER = r"(curt[oa]|curtinho|breve|simples|devagar|direto|facil|clar[oa]|objetiv[oa]|resumid[oa]|rapido|pouco|baixo|educad[oa]|paciente)"
_YOU = r"(voce|vc)"
_ANSWERED = r"(os? (precos?|valor|valores)|as? (perguntas?|quantidades?))"
_NOT_THE_AGENT = re.compile(
    r"\b(clientes?|el[ea]s?) ((ja|me|sempre|so) )*(pergunt(a|am|ou|aram)|f(ez|az|izeram|azem))( (de novo|outra vez|demais|muito|muitas perguntas))?\b"
    r"|\bja contei \d+\b(?! vez)|\bja informei n[oa]\b|\bnao entend(i|o) (a|essa|esta) (receita|embalagem|nota)\b"
)
_COMPLAINTS = {
    "repetiu": re.compile(
        rf"\bja (te|lhe) ({_TOLD}|passei)\b|\bja ({_TOLD}|passei) {_ANSWERED}\b(?! (com|pra|para|pro|pras|pros|ao?|aos) )"
        rf"|\bja {_TOLD}(?! (com|pra|para|pro|pras|pros|ao?|aos|as|os?|do|da|de|um|uma)\b)"
        r"|\beu ja tinha (te |lhe )?(falado|dito|respondido|contado|explicado|informado)\b"
        r"|\b(pergunt(ou|ando|a|ar)|perguntas?) (isso |isto |a mesma coisa |tudo )?(de novo|outra vez|novamente)\b"
        r"|\bde novo (essa|esta|a mesma) pergunta\b|\b(a|essa|esta) mesma pergunta\b|\b(sempre|pergunt\w+|repet\w+) a mesma coisa\b"
        r"|\b(voce|vc) ja (me )?perguntou\b|\bja (me )?perguntou (isso|isto)\b"
        r"|\bquantas vezes (\w+ ){0,5}(falar|dizer|repetir|responder|explicar)\b"
        r"|\b(ta|esta|fica|voce|vc) (se )?repetindo\b|\b(para|pare) de (se )?repetir\b"
    ),
    "errou": re.compile(
        r"\bnao foi (isso|isto|o) que (eu )?(disse|falei|pedi|perguntei)\b"
        rf"|\b{_YOU} (nao (entendeu|anotou|registrou|guardou|ouviu|leu)|errou|esqueceu|se enganou|(esta|ta) errad[oa])\b"
    ),
    "confuso": re.compile(
        r"\bnao (estou |to )?entend(i|endo)\b|^((ta|esta|e|que) )?((muito|meio|bem|tao) )?confus[oa]\b"
        r"|\b(voce|vc|isso|isto|tudo|texto|mensagem|resposta|explicacao|ficou|fiquei|estou|to) ((ta|esta|e|ficou) )?((muito|meio|bem|tao) )?confus[oa]\b"
    ),
    "jeito": re.compile(
        rf"\b(fala|fale|escreve|escreva|explica|explique|responde|responda|seja) (comigo )?((mais )?{_MANNER}|menos)\b|\btextao\b"
        r"|\b(texto|mensagem|resposta) ((ta|esta|e|muito|tao) )*(grande|long[oa]|comprid[oa])\b|^(isso )?(ta|esta) muito (long|comprid)[oa]\b"
        r"(?! [oa]s? (?!texto|mensagem|resposta))"
        rf"|\b{_YOU} (fala|escreve) (demais|muito)\b(?! bem)"
        r"|(?<!tenho )(?<!tinha )\bmuit[oa]s? (texto|perguntas?)\b"
        r"|\bpergunta (demais|muito)\b(?! (boa|bom|legal|importante|dificil))"
    ),
}
_SHOWN = re.compile(rf"\bf\d+: “[^”]{{0,{WORDS}}}”")
_REMOVAL = re.compile(
    r"(?P<verb>apag(?:a|ar|ue)|remov(?:a|e|er)|exclu(?:a|i|ir)|delet(?:a|ar|e)|tir(?:a|ar|e))\b(?P<rest>.*)",
    re.IGNORECASE | re.DOTALL,
)
_AROUND = re.compile(r"\b(f\d+|e|os?|pedidos?|comentarios?|pra mim|para mim|por favor)\b")
_UNNAMED = re.compile(r"(tudo|todos|isso|ess[ea]|est[ea]|(o )?(primeiro|segundo|terceiro|ultimo))?")


def complaint(message: str) -> str:
    """What she complains about, or nothing. It only makes a note and a warning to the model, so a wrong guess costs little."""
    if len(message) > PASTED:
        return ""
    words = _NOT_THE_AGENT.sub(" ", norm(plain_speech(message)))
    return next((kind for kind, pattern in _COMPLAINTS.items() if pattern.search(words)), "")


def require_hers(message: str, quote: str) -> None:
    if len(message) > PASTED:
        raise SaborError("esse trecho veio de um texto longo, que pode ser colado", "peça a ela que diga o pedido em uma frase")
    if len(quote) > WORDS:
        raise SaborError("o trecho não é curto", f"copie só o pedido dela, com até {WORDS} letras")


def keep(state: dict, words: str, comment: bool = False) -> None:
    """What she asked in the conversation and what she typed in /feedback leave the list separately, so praise never pushes out a request."""
    words = " ".join(words.translate(str.maketrans({"<": " ", ">": " ", "“": '"', "”": '"'})).split())
    words = words if len(words) <= WORDS else words[: WORDS - 1].rstrip() + "…"
    before = [r for r in state.get(SAVED, []) if _same(r["ela_disse"]) == _same(words)]
    comment = comment and all(r["comentario"] for r in before)  # a request typed again is still a request
    rows = [r for r in state.get(SAVED, []) if r not in before]
    state[COUNT] = state.get(COUNT, 0) + 1
    rows.append({"id": f"f{state[COUNT]}", "ela_disse": words, "comentario": comment, "at": now()})
    alike = [r["id"] for r in rows if r["comentario"] == comment]
    state[SAVED] = [r for r in rows if r["id"] not in alike[:-KEPT]]


def _same(words: str) -> str:
    return norm(words) or words  # a picture has no letters to compare


def remove(state: dict, ids: list[str]) -> None:
    rows = state.get(SAVED, [])
    if unknown := sorted(set(ids) - {r["id"] for r in rows}):
        raise SaborError(f"não há pedido {', '.join(unknown)}", f"os guardados são: {'; '.join(shown(state)) or 'nenhum'}")
    state[SAVED] = [r for r in rows if r["id"] not in ids]


def shown(state: dict) -> list[str]:
    return [f"{r['id']}: “{r['ela_disse']}”" for r in state.get(SAVED, [])]


def without(text: str) -> str:
    """The text without her saved words: an amount she complained about is not an amount that the agent may repeat."""
    return _SHOWN.sub("", text)


def removal(text: str) -> list[str] | None:
    """The numbers she wants out. An empty list is a removal that names none, and None is a comment."""
    if not (found := _REMOVAL.match(text)):
        return None
    rest = norm(found["rest"])
    left = _AROUND.sub("", rest).strip()
    if ids := [f"f{n}" for n in re.findall(r"\bf(\d+)\b", rest)]:
        return None if left else ids
    return [] if _UNNAMED.fullmatch(left) and not found["verb"].lower().startswith("tir") else None
