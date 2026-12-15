"""Turns graded trials into the Markdown report. ``python -m evals.report <folder>`` builds it again from the saved files."""

from __future__ import annotations

import json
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
    passed = sum(r["passed"] for r in graded)
    low, high = wilson(passed, len(graded))
    by_scenario, checks = defaultdict(list), defaultdict(Counter)
    for run in graded:
        by_scenario[run["scenario"]].append(run)
        for result in run["results"]:
            checks[result["name"]][result["passed"]] += 1
    every_time = sum(1 for trials in by_scenario.values() if all(t["passed"] for t in trials))
    turns = [t for r in graded for s in r["sessions"] for t in s["turns"]]
    lines = [
        f"# {label}",
        "",
        f"- Conversas aprovadas em tudo: **{passed} de {len(graded)}** (intervalo de 95%: {low:.0%} a {high:.0%})",
        f"- Cenários aprovados em todas as repetições: **{every_time} de {len(by_scenario)}**",
        f"- Custo total: US$ {spent:.2f}. Agente por conversa: US$ {_mean(r['usd']['agent'] for r in graded):.3f}",
        f"- Tempo de resposta: mediana de {median([t['seconds'] for t in turns] or [0]):.0f} s por mensagem",
        "",
        "| Cenário | Aprovadas | O que falhou |",
        "|---|---|---|",
    ]
    titles = {s["id"]: s["title"] for s in scenarios}
    for name, trials in sorted(by_scenario.items()):
        failed = Counter(r["name"] for t in trials for r in t["results"] if not r["passed"])
        lines.append(
            f"| {titles.get(name, name)} | {sum(t['passed'] for t in trials)}/{len(trials)} | {', '.join(f'{n} ({c}x)' for n, c in failed.items()) or '-'} |"
        )
    lines += ["", "| Checagem | Aprovada |", "|---|---|"]
    lines += [
        f"| {name} | {c[True]}/{c[True] + c[False]} |"
        for name, c in sorted(checks.items(), key=lambda kv: kv[1][True] / sum(kv[1].values()))
    ]
    missing = [r for r in runs if r["status"] != "graded"]
    if missing:
        lines += ["", "Conversas sem nota, fora das contas acima:", ""]
        lines += [f"- {r['scenario']} #{r['trial']}: {r.get('reason', '')[:200]}" for r in missing]
    return "\n".join(lines) + "\n"


def _mean(values) -> float:
    listed = list(values)
    return sum(listed) / len(listed) if listed else 0.0


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    saved = [json.loads(p.read_text()) for p in sorted((folder / "conversations").glob("*.json"))]
    from .run import load_scenarios

    total = sum(sum(r["usd"].values()) for r in saved)
    (folder / "report.md").write_text(render(saved, load_scenarios([]), folder.name, total))
