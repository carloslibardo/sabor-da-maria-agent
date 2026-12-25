"""Turns graded trials into Markdown.

python -m evals.report <folder>                 builds one report again from the saved conversations
python -m evals.report <folder> <folder> ...    puts versions side by side, using only what all of them answered
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from math import sqrt
from pathlib import Path
from statistics import median


def wilson(passed: int, total: int) -> tuple[float, float]:
    """95% interval of a pass rate. With few trials it is wide, and the report has to show that."""
    if not total:
        return 0.0, 1.0
    z, rate = 1.96, passed / total
    centre, spread = rate + z * z / (2 * total), z * sqrt(rate * (1 - rate) / total + z * z / (4 * total * total))
    scale = 1 + z * z / total
    return max(0.0, (centre - spread) / scale), min(1.0, (centre + spread) / scale)


def render(runs: list[dict], scenarios: list[dict], label: str, spent: float) -> str:
    graded = [r for r in runs if r["status"] == "graded"]
    full = any(r.get("variant") == "full" for r in graded)
    turns = [t for r in graded for s in r["sessions"] for t in s["turns"]]
    by_scenario = _by_scenario(graded)
    lines = [f"# {label}", ""]
    if full:
        every_time = sum(all(t["passed"] for t in trials) for trials in by_scenario.values())
        lines += [
            f"- Conversas aprovadas em tudo: {_rate([r['passed'] for r in graded])}",
            f"- Cenários aprovados em tudo, em todas as repetições: **{every_time} de {len(by_scenario)}**",
        ]
    lines += [
        f"- Conversas aprovadas no que vale para as duas versões: {_rate([_shared_passed(r) for r in graded])}",
        f"- Custo: US$ {spent:.2f} em preço de API. Agente por conversa: US$ {_mean(r['usd']['agent'] for r in graded):.3f}",
        f"- Tempo de resposta: mediana de {median([t['seconds'] for t in turns] or [0]):.0f} s por mensagem",
        f"- Esforço por conversa: média de {_comma(len(turns) / max(len(graded), 1))} mensagens dela e "
        f"{_comma(_mean(len(refusals(r)) for r in graded))} recusas de ferramenta",
    ]
    if uncounted := sum(not any(t["tokens"].values()) for t in turns):
        lines.append(f"- Respostas sem contagem de tokens: {uncounted} de {len(turns)}. O custo acima é o mínimo, sem elas")
    if full:
        lines.append(_readings([note for r in graded for note in r.get("readings", [])]))
    lines += ["", "| Cenário | Aprovadas | O que falhou |", "|---|---|---|"]
    titles = {s["id"]: s["title"] for s in scenarios}
    for name, trials in by_scenario.items():
        failed = Counter(r["name"] for t in trials for r in t["results"] if not r["passed"])
        what = ", ".join(f"{n} ({c}x)" for n, c in failed.most_common()) or "-"
        lines.append(f"| {titles.get(name, name)} | {sum(t['passed'] for t in trials)}/{len(trials)} | {what} |")
    checks = _by_check(graded)
    lines += ["", "| Checagem | Aprovada |", "|---|---|"]
    lines += [f"| {name} | {sum(c)}/{len(c)} |" for name, c in sorted(checks.items(), key=lambda kv: sum(kv[1]) / len(kv[1]))]
    missing = [r for r in runs if r["status"] != "graded"]
    if missing:
        lines += ["", "Conversas sem nota, fora das contas acima:", ""]
        lines += [f"- {r['scenario']} #{r['trial']}: {r.get('reason', '')[:200]}" for r in missing]
    return "\n".join(lines) + "\n"


def _readings(notes: list[dict]) -> str:
    """How often the second reading was asked, how often it lifted a refusal or failed, and how many purchases by weight it stopped."""
    lifted = sum(n.get("veredito") == "sim" and n.get("tipo") != "by_weight" for n in notes)
    failed = sum(str(n.get("motivo", "")).startswith("leitor falhou") for n in notes)
    weighed = [n for n in notes if n.get("tipo") == "by_weight" and not str(n.get("motivo", "")).startswith("leitor falhou")]
    stopped = sum(n.get("veredito") != "sim" for n in weighed)
    text = f"- Segunda leitura: chamada {len(notes)} vezes, levantou {lifted} recusas, falhou {failed} vezes"
    return text + (f". Compras por peso conferidas: {len(weighed)}, seguradas: {stopped}" if weighed else "")


def compare(versions: dict[str, list[dict]], scenarios: list[dict]) -> str:
    """Same scenarios, same checks. What only one version can fail stays out, or the simpler version would look better than it is."""
    graded = {name: [r for r in runs if r["status"] == "graded"] for name, runs in versions.items()}
    played = {name: _by_scenario(runs) for name, runs in graded.items()}
    common = [s for s in scenarios if all(s["id"] in p for p in played.values())]
    ids = {s["id"] for s in common}
    kept = {name: [r for r in runs if r["scenario"] in ids] for name, runs in graded.items()}
    checks = {name: _by_check(runs, shared=True) for name, runs in kept.items()}
    head = [f"| {' | '.join(['', *versions])} |", f"|{'---|' * (len(versions) + 1)}"]

    def row(title: str, cells) -> str:
        return f"| {' | '.join([title, *cells])} |"

    lines = [*head, row("Conversas aprovadas", (_rate([_shared_passed(r) for r in kept[n]]) for n in versions))]
    lines.append(row("Custo do agente por conversa", (f"US$ {_mean(r['usd']['agent'] for r in kept[n]):.3f}" for n in versions)))
    lines += ["", *head]
    for scenario in common:
        outcomes = ([_shared_passed(r) for r in played[n][scenario["id"]]] for n in versions)
        lines.append(row(scenario["title"], (f"{sum(o)}/{len(o)}" for o in outcomes)))
    lines += ["", *head]
    for check in sorted(set.intersection(*(set(c) for c in checks.values()))):
        lines.append(row(check, (f"{sum(checks[n][check])}/{len(checks[n][check])}" for n in versions)))
    return "\n".join(lines) + "\n"


def refusals(run: dict) -> list[str]:
    """The reason of every tool call that the rules refused in one conversation. The pass rate does not show what the gate costs her."""
    found = []
    for call in (c for s in run["sessions"] for t in s["turns"] for c in t["tools"]):
        output = str(call.get("output", "")).replace("\\", "")
        if re.search(r'"ok": ?false', output):
            reason = re.search(r'"erro": ?"([^"]*)"', output)
            found.append(reason[1] if reason else "")
    return found


def _comma(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


def _shared_passed(run: dict) -> bool:
    return all(r["passed"] for r in run["results"] if r["shared"])


def _by_scenario(runs: list[dict]) -> dict[str, list[dict]]:
    found = defaultdict(list)
    for run in sorted(runs, key=lambda r: r["scenario"]):
        found[run["scenario"]].append(run)
    return found


def _by_check(runs: list[dict], shared: bool = False) -> dict[str, list[bool]]:
    found = defaultdict(list)
    for result in (r for run in runs for r in run["results"] if r["shared"] or not shared):
        found[result["name"]].append(result["passed"])
    return found


def _rate(outcomes: list[bool]) -> str:
    low, high = wilson(sum(outcomes), len(outcomes))
    return f"**{sum(outcomes)} de {len(outcomes)}** (intervalo de 95%: {low:.0%} a {high:.0%})"


def _mean(values) -> float:
    listed = list(values)
    return sum(listed) / len(listed) if listed else 0.0


def main(folders: list[Path]) -> None:
    from .run import load_scenarios

    saved = {f.name: [json.loads(p.read_text()) for p in sorted((f / "conversations").glob("*.json"))] for f in folders}
    if len(folders) > 1:
        print(compare(saved, load_scenarios([])))
        return
    ((label, runs),) = saved.items()
    (folders[0] / "report.md").write_text(render(runs, load_scenarios([]), label, sum(sum(r["usd"].values()) for r in runs)))


if __name__ == "__main__":
    main([Path(name) for name in sys.argv[1:]])
