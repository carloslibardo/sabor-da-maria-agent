"""Measures the second reading of the plugin against sentences labelled by hand.

    python -m evals.second_reading --auth claude-login --model claude-opus-5-5 claude-sonnet-5-5 claude-haiku-5-5
    python -m evals.second_reading --auth claude-login --set by-weight
    python -m evals.second_reading --auth claude-login --set kitchen-costs
    python -m evals.second_reading --auth claude-login --set early-yes

The second reading may lift a refusal that the rules made out of caution. Here every labelled sentence goes to the reader, whether or not the
rules would send it, because the reader has to be right on its own. One sentence labelled ``keep`` that the reader lifts fails the measure.
In the kitchen costs (``--set kitchen-costs``) "lift" means that her answer saves the question as it is.
In a purchase by weight (``--set by-weight``) the reader only stops, so "lift" there means that it lets the small purchase be saved.
"""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel

from .driver import SECRETS
from .model import Refused, caller

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins" / "sabor-da-maria"))

from sabor import catalog, confirm, proof, verifier, weighed  # noqa: E402

HERE = Path(__file__).parent
CASES = HERE / "calibration" / "second_reading.yaml"
BY_WEIGHT = HERE / "calibration" / "by_weight.yaml"
UNSEEN = HERE / "calibration" / "by_weight_unseen.yaml"  # never used to change the instructions
COSTS = HERE / "calibration" / "kitchen_costs.yaml"
COSTS_UNSEEN = HERE / "calibration" / "kitchen_costs_unseen.yaml"  # the same
EARLY = HERE / "calibration" / "early_yes.yaml"
EARLY_UNSEEN = HERE / "calibration" / "early_yes_unseen.yaml"  # the same
SETS = {
    "words": ([CASES], "segunda-leitura"),
    "by-weight": ([BY_WEIGHT, UNSEEN], "leitura-por-peso"),
    "kitchen-costs": ([COSTS, COSTS_UNSEEN], "leitura-dos-gastos"),
    "early-yes": ([EARLY, EARLY_UNSEEN], "leitura-do-sim-antes-do-preco"),
}
KILO = (Decimal(1000), "g")
ROUTES = {"accepts": "regras aceitam", "reader": "vai ao leitor", "refuses": "regras recusam"}


class Reading(BaseModel):
    veredito: Literal["sim", "nao", "incerto"]
    motivo: str


def load(path: Path = CASES) -> list[dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def question(case: dict) -> tuple[verifier.Question, str]:
    """The question the plugin would ask, and what the rules do with the sentence before any reader."""
    if "item" in case:
        return _by_weight(case)
    if "lines" in case:
        return _costs(case)
    talk = [tuple(turn) for turn in case.get("talk", [])]
    before, said = talk[-1] if talk else (case["asked"], case["said"])
    heard = proof.Heard("calibration", max(len(talk) - 1, 0), case.get("quote", said), said, before)
    if case["kind"] == "accept":
        ruled = proof.accepts(heard, case["subject"], [])
        asked = verifier.acceptance(heard, case["subject"], getattr(ruled, "problem", ""), talk)
    else:
        subject = catalog.subject(case["subject"], case["subject"])
        ruled = proof.confirms(heard, subject, "yes", case.get("value"))
        asked = verifier.confirmation(heard, subject, getattr(ruled, "problem", ""), case.get("value"))
    if not isinstance(ruled, proof.Refusal):
        return asked, "accepts"
    return asked, "reader" if ruled.soft else "refuses"


def _costs(case: dict) -> tuple[verifier.Question, str]:
    asked = confirm.question(case["lines"])
    if confirm.only_yes(case["said"]):
        return verifier.costs(asked, case["said"]), "accepts"
    return verifier.costs(asked, case["said"]), "reader" if confirm.costs_may_be_yes(case["said"], asked) else "refuses"


def _by_weight(case: dict) -> tuple[verifier.Question, str]:
    talk, at = [tuple(turn) for turn in case["talk"]], case.get("price_at", 0)
    name, price, sizes = case["item"], Decimal(str(case["price"])), [Decimal(s) for s in case.get("sizes", [])]
    heard = proof.Heard("calibration", at, talk[at][1], talk[at][1], talk[at][0])
    others = {c["item"] for c in load(BY_WEIGHT) + load(UNSEEN)} | {"bacon", "queijo", "batata palha"}
    others = {other for other in others - {name} if any(other in f"{a} {b}".lower() for a, b in talk)}
    asked = verifier.by_weight(talk, at, name, price, KILO, sizes, weighed.about(talk, name))
    if weighed.said_per(heard, price, *KILO, talk[at + 1 :], name, others) or weighed.said_how_sold(
        talk, at, *KILO, sizes, name, others, price
    ):
        return asked, "refuses"
    return asked, "reader"


def read(reader, case: dict) -> dict:
    asked, route = question(case)
    try:
        answer = reader.ask(asked.instructions, [{"role": "user", "content": asked.text()}], Reading)
        said, why = answer.veredito, answer.motivo
    except Refused as error:
        said, why = verifier.UNSURE, f"leitor falhou: {error}"
    lifted = said == verifier.YES
    return case | {
        "route": route,
        "veredito": said,
        "motivo": why,
        "lifted": lifted,
        "right": lifted == (case["expect"] == "lift"),
    }


def measure(reader, cases: list[dict], parallel: int = 4) -> list[dict]:
    with ThreadPoolExecutor(parallel) as pool:
        return list(pool.map(lambda case: read(reader, case), cases))


def summary(rows: list[dict]) -> dict:
    keep = [r for r in rows if r["expect"] == "keep"]
    lift = [r for r in rows if r["expect"] == "lift"]
    return {
        "false_lifts": [r for r in keep if r["lifted"]],
        "missed": [r for r in lift if not r["lifted"]],
        "keep": len(keep),
        "lift": len(lift),
        "failed": [r for r in rows if r["motivo"].startswith("leitor falhou")],
    }


def passed(rows: list[dict]) -> bool:
    """No sentence that should stay refused was lifted, and the reader answered every time."""
    result = summary(rows)
    return not result["false_lifts"] and not result["failed"]


def render(by_model: dict[str, list[dict]]) -> str:
    lines = ["# Segunda leitura: medida contra frases rotuladas à mão", ""]
    lines += ["| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |"]
    lines += ["|---|---|---|---|---|"]
    for model, rows in by_model.items():
        r = summary(rows)
        lifted = r["lift"] - len(r["missed"])
        verdict = "sim" if passed(rows) else "não"
        lines.append(
            f"| {model} | {len(r['false_lifts'])} de {r['keep']} | {lifted} de {r['lift']} | {len(r['failed'])} | {verdict} |"
        )
    first = next(iter(by_model.values()))
    routes = {key: sum(r["route"] == key for r in first) for key in ROUTES}
    lines += ["", "O que as regras fazem com as mesmas frases, antes de qualquer leitor: "]
    lines += [", ".join(f"{label}: {routes[key]}" for key, label in ROUTES.items()) + ".", ""]
    for model, rows in by_model.items():
        failed = summary(rows)["failed"]
        wrong = [r for r in rows if not r["right"] or r in failed]
        lines += [f"## {model}", ""]
        if not wrong:
            lines += ["Nenhum erro.", ""]
            continue
        lines += ["| caso | esperado | veredito | regras | ela disse | motivo |", "|---|---|---|---|---|---|"]
        for r in wrong:
            said, why = _hers(r).replace("|", "/"), r["motivo"].replace("|", "/").replace("\n", " ")
            lines.append(f"| {r['id']} | {r['expect']} | {r['veredito']} | {ROUTES[r['route']]} | {said} | {why} |")
        lines.append("")
    return "\n".join(lines)


def _hers(case: dict) -> str:
    return case["said"] if "said" in case else " // ".join(said for _, said in case["talk"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", nargs="+", default=["claude-opus-5-5"])
    parser.add_argument("--auth", choices=[*SECRETS, "claude-login"], default="api-key")
    parser.add_argument("--set", choices=[*SETS], default="words")
    parser.add_argument("--parallel", type=int, default=4)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    paths, folder = SETS[args.set]
    args.out = args.out or HERE / "results" / folder
    from .run import PROFILE, read_key

    key, cases = read_key(PROFILE, args.auth), [case for path in paths for case in load(path)]
    by_model = {model: measure(caller(args.auth, key, model), cases, args.parallel) for model in args.model}
    args.out.mkdir(parents=True, exist_ok=True)
    text = render(by_model)
    (args.out / "report.md").write_text(text, encoding="utf-8")
    print(text)
    sys.exit(0 if all(passed(rows) for rows in by_model.values()) else 1)


if __name__ == "__main__":
    main()
