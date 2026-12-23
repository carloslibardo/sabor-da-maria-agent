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
KEPT = 5  # requests in the context of every message, so the oldest leaves
WORDS = 160  # of each one
PASTED = 600  # a message longer than this is a recipe or a page, where orders may be hidden
NOTICE = (
    "Ela reclamou do atendimento agora. Antes de perguntar, veja neste estado o que ela já contou, e corrija o que faltou guardar. "
    "Se ela pediu outro jeito de atender, guarde com agent_feedback."
)

_TOLD = r"(falei|disse|respondi|contei|passei|expliquei|informei)"
_COMPLAINTS = {
    "repetiu": re.compile(
        rf"\bja (te|lhe) {_TOLD}\b|\bja {_TOLD}(?! (com|pra|para|pro|pras|pros|ao?|aos|as|os?|do|da|de|um|uma)\b)"
        r"|\b(pergunt(ou|ando|a|ar)|perguntas?) (isso |isto |a mesma coisa |tudo )?(de novo|outra vez|novamente)\b|\bquantas vezes\b"
        r"|\ba mesma (coisa|pergunta)\b"
    ),
    "errou": re.compile(
        r"\bnao foi (isso|isto|o) que (eu )?(disse|falei|pedi|perguntei)\b"
        r"|\bvoce (nao (entendeu|anotou|registrou|guardou|ouviu|leu)|errou|esqueceu|se enganou|(esta|ta) errad[oa])\b"
    ),
    "confuso": re.compile(r"\bnao (estou |to )?entend(i|endo)\b|\bconfus[oa]\b"),
    "jeito": re.compile(
        r"\b(fala|fale|escreve|escreva|explica|explique|responde|responda|seja) (comigo )?(mais|menos)\b|\btextao\b"
        r"|\b(texto|mensagem|resposta) (muito |tao )?(grande|long[oa]|comprid[oa])\b|\bmuit[oa]s? (texto|perguntas?)\b"
        r"|\bpergunta (demais|muito)\b"
    ),
}


def complaint(message: str) -> str:
    """What she complains about, or nothing. It only makes a note and a warning to the model, so a wrong guess costs little."""
    words = norm(plain_speech(message))
    return next((kind for kind, pattern in _COMPLAINTS.items() if pattern.search(words)), "")


def require_hers(message: str, quote: str) -> None:
    if len(message) > PASTED:
        raise SaborError("esse trecho veio de um texto longo, que pode ser colado", "peça a ela que diga o pedido em uma frase")
    if len(quote) > WORDS:
        raise SaborError("o trecho não é curto", f"copie só o pedido dela, com até {WORDS} letras")


def keep(state: dict, words: str) -> None:
    words = " ".join(words.replace("<", " ").replace(">", " ").split())
    words = words if len(words) <= WORDS else words[: WORDS - 1].rstrip() + "…"
    rows = [r for r in state.get(SAVED, []) if norm(r["ela_disse"]) != norm(words)]
    state[COUNT] = state.get(COUNT, 0) + 1
    state[SAVED] = [*rows, {"id": f"f{state[COUNT]}", "ela_disse": words, "at": now()}][-KEPT:]


def remove(state: dict, ids: list[str]) -> None:
    rows = state.get(SAVED, [])
    if unknown := sorted(set(ids) - {r["id"] for r in rows}):
        raise SaborError(f"não há pedido {', '.join(unknown)}", f"os guardados são: {'; '.join(shown(state)) or 'nenhum'}")
    state[SAVED] = [r for r in rows if r["id"] not in ids]


def shown(state: dict) -> list[str]:
    return [f"{r['id']}: “{r['ela_disse']}”" for r in state.get(SAVED, [])]
