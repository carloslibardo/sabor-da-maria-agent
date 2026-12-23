"""Reads the refusals that the plugin kept and groups them by reason, so that a person can tell which ones were wrong.

    python -m evals.refusals                 the installed profile
    python -m evals.refusals <folder>        another profile, or any folder with a refusals.jsonl

Every time a tool refuses a call, the plugin notes the reason, her latest message and the question she was answering. A refusal that should
have passed, or a pass that should have been refused, becomes one more case in tests/unit/test_proof.py before the rule changes.

It also lists repeats.jsonl: prices that the agent asked for again after she had given them. And feedback.jsonl: what people said about the
agent, by /feedback, in the conversation, or noticed in a complaint.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins" / "sabor-da-maria"))

from sabor import catalog  # noqa: E402
from sabor.text import norm  # noqa: E402

PROFILE = Path(os.environ.get("SABOR_PROFILE", Path.home() / ".hermes" / "profiles" / "sabor"))
FILE = "refusals.jsonl"
REPEATS = "repeats.jsonl"
FEEDBACK = "feedback.jsonl"
SHOWN = 5
_SUBJECTS = sorted({item.label for item in [*catalog.CATALOG, *catalog.OPERATIONAL.values()]}, key=len, reverse=True)
_DETAIL = re.compile("“[^”]*”|R\\$ ?[\\d.,]+|\\d+(?:[.,]\\d+)?|" + "|".join(re.escape(label) for label in _SUBJECTS))


def load(folder: Path, name: str = FILE) -> list[dict]:
    file = next((f for f in (folder / name, folder / "sabor-da-maria" / name) if f.is_file()), None)
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()] if file else []


def kind(reason: str) -> str:
    """The reason without what changes from one refusal to the next: the quote, the amount and the subject."""
    quotes = re.sub("“[^”]*”", "“…”", reason)
    return re.sub(r"(…\\s*)+", "… ", _DETAIL.sub(lambda m: m[0] if m[0] == "“…”" else "…", quotes)).strip()


def render(rows: list[dict]) -> str:
    if not rows:
        return "Nenhuma recusa registrada.\n"
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[kind(row.get("erro", ""))].append(row)
    lines = [f"# {len(rows)} recusas", ""]
    for reason, found in sorted(groups.items(), key=lambda item: -len(item[1])):
        lines += [f"## {reason} ({len(found)})", ""]
        for row in found[-SHOWN:][::-1]:
            asked = f" · pergunta: “{row['pergunta'][-160:]}”" if row.get("pergunta") else ""
            lines.append(f"- `{row.get('tool', '')}`{asked} · ela disse: “{row.get('ela_disse', '')[:240]}”")
        lines.append("")
    return "\n".join(lines)


def render_repeats(rows: list[dict]) -> str:
    """Prices the agent asked for although she had already given them. No tool refuses that, so it has its own list."""
    if not rows:
        return ""
    lines = [f"# {len(rows)} " + ("pergunta de preço repetida" if len(rows) == 1 else "perguntas de preço repetidas"), ""]
    for row in rows[-SHOWN:][::-1]:
        lines.append(
            f"- {row['item']} já estava em {row['preco']} · ela disse: “{row['ela_disse'][:240]}” · resposta: “{row['resposta'][-240:]}”"
        )
    return "\n".join([*lines, ""])


def _same_complaint(row: dict, noticed: dict) -> bool:
    """The code noticed the message, and the model also saved a part of it."""
    return row.get("session") == noticed.get("session") and _words(row) in _words(noticed)


def _words(row: dict) -> str:
    return f" {norm(row['ela_disse']) or row['ela_disse']} "


def render_feedback(rows: list[dict]) -> str:
    """What people said about the agent, with the reply that came before it. A person decides which ones become a test."""
    if not rows:
        return ""
    noticed = [r for r in rows if r.get("origem") == "percebido"]
    rows = [r for r in rows if r.get("origem") != "conversa" or not any(_same_complaint(r, n) for n in noticed)]
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row.get("tipo") or row.get("origem", "")].append(row)
    lines = [f"# {len(rows)} " + ("comentário" if len(rows) == 1 else "comentários") + " sobre o agente", ""]
    for kind_of, found in sorted(groups.items(), key=lambda item: -len(item[1])):
        lines += [f"## {kind_of} ({len(found)})", ""]
        for row in found[-SHOWN:][::-1]:
            before = f" · resposta antes: “{row['resposta'][-240:]}”" if row.get("resposta") else ""
            lines.append(f"- “{row['ela_disse'][:400]}”{before}")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else PROFILE
    print(render(load(folder)))
    print(render_repeats(load(folder, REPEATS)))
    print(render_feedback(load(folder, FEEDBACK)))
