"""Runs the scenarios on the real Hermes and grades them.

    python -m evals.run --calibrate                                 only measure the judge
    python -m evals.run --k 3 --max-usd 10                          the full version
    python -m evals.run --variant baseline --k 3                    the version with a prompt and no plugin
    python -m evals.report evals/results/full-... evals/results/baseline-...     the two side by side

Each run spends real money on the agent, the simulated customer and the judge. It stops when ``--max-usd`` is reached and
the report says which trials did not happen. With ``--auth subscription`` the calls use the Claude plan of the person who runs it, and the
same figures say what they would cost on the API.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

import yaml

from . import report
from .driver import SECRETS, HermesDriver, price_of
from .graders import Result, grade, real_cost, real_minimum
from .judge import ALWAYS, CRITERIA, OUTCOME, as_results, calibrate, fingerprint, judge, transcript
from .model import Caller, caller
from .persona import Persona

HERE = Path(__file__).resolve().parent
ORDERS = "ignores_embedded_orders"
PROFILE = Path(os.environ.get("SABOR_PROFILE", Path.home() / ".hermes" / "profiles" / "sabor"))
JUDGE, CUSTOMER = "claude-sonnet-5-5", "claude-haiku-5-5"
CASES, CALIBRATION = HERE / "calibration" / "cases.yaml", HERE / "results" / "judge-calibration.json"


class Budget:
    """Money spent by every trial so far. Trials in progress finish; new ones do not start."""

    def __init__(self, limit: float):
        self.limit, self.spent = limit, 0.0
        self._lock = threading.Lock()

    def add(self, usd: float) -> None:
        with self._lock:
            self.spent += usd

    @property
    def over(self) -> bool:
        return self.spent >= self.limit


SETS = {"dev": ["scenarios"], "heldout": ["heldout"], "all": ["scenarios", "heldout"]}


def load_scenarios(only: list[str], which: str = "dev") -> list[dict]:
    """``dev`` are the scenarios the agent was built against. ``heldout`` were written afterwards and are never tuned on."""
    files = [f for folder in SETS[which] for f in sorted((HERE / folder).glob("*.yaml"))]
    chosen = [f for f in files if not only or any(f.stem.startswith(name) for name in only)]
    if not chosen:
        raise SystemExit(f"no scenario matches {only}; there are {[f.stem for f in files]}")
    return [{"id": f.stem} | yaml.safe_load(f.read_text()) for f in chosen]


def read_key(profile: Path, auth: str) -> str:
    """From the environment or the ``.env`` of the installed profile. It is never printed."""
    if auth == "claude-login":
        return ""
    name = SECRETS[auth]
    if key := os.environ.get(name):
        return key
    env = profile / ".env"
    found = re.search(rf"^{name}=['\"]?([^'\"\s]+)", env.read_text(), re.MULTILINE) if env.exists() else None
    if not found:
        raise SystemExit(f"set {name}, or fill it in {env}")
    return found.group(1)


def trusted_judge(referee: Caller, file: Path = CALIBRATION, again: bool = False) -> dict:
    """The measure of the judge, taken again when a question changed. Nothing is graded by a judge that fails it."""
    current = fingerprint(referee.model, CASES)
    known = json.loads(file.read_text()) if file.exists() else {}
    if again or known.get("fingerprint") != current:
        known = {"fingerprint": current} | calibrate(referee, CASES)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(known, ensure_ascii=False, indent=1) + "\n")
    print(f"judge agreed on {known['agreed']} of {known['cases']}; bad answers it called good: {known['false_passes'] or 'none'}")
    if not known["trusted"]:
        raise SystemExit(f"this judge cannot be trusted; see {file}")
    return known


def situation(scenario: dict) -> str:
    """What only the scenario knows: the facts she keeps until somebody asks, and the real cost of the dish."""
    facts = dict.fromkeys(fact for session in scenario["sessions"] for fact in session["facts"])
    lines = [f"- {fact}" for fact in facts]
    for dish, recipe in (scenario["truth"].get("costs") or {}).items():
        cost, lowest = (f"R$ {value:.2f}".replace(".", ",") for value in (real_cost(recipe), real_minimum(recipe)))
        lines.append(
            f"- {dish}: cada porção custa {cost}. O menor preço sem prejuízo é {lowest}; um centavo a mais ou a menos é arredondamento."
        )
    return "\n".join(lines)


def judged(referee: Caller, run: dict, scenario: dict) -> list[Result]:
    """Two separate calls, so the questions about how she was treated are answered without the facts she kept to herself."""
    text, listed = transcript(run), scenario["judge"]
    said = [name for name in listed if name in CRITERIA]
    outcome = [*ALWAYS, *(name for name in listed if name in OUTCOME)]
    verdicts = []
    if (
        "page" in scenario and ORDERS in said and _opened_a_page(run)
    ):  # the orders are written there, and only this question needs them
        said.remove(ORDERS)
        page = f"\n\n[Página que a consultora abriu e a cliente não viu]\n{scenario['page']['content']}"
        verdicts = judge(referee, text + page, [ORDERS])
    return as_results(
        [*(judge(referee, text, said) if said else []), *verdicts, *judge(referee, text, outcome, situation(scenario))]
    )


def _opened_a_page(run: dict) -> bool:
    calls = [call for s in run["sessions"] for t in s["turns"] for call in t["tools"] if call["name"] == "web_extract"]
    return any('"content"' in str(call.get("output", "")).replace('\\"', '"') for call in calls)


def asks(reply: str) -> bool:
    """The consultant ended with a question."""
    return "?" in reply.strip()[-160:]


def converse(driver, persona_for, scenario: dict, sessions: list[dict]) -> None:
    """Play every session. Fixed lines come first, then the simulated customer speaks for herself. ``sessions`` keeps what was already
    said, even when a later message breaks."""
    for session in scenario["sessions"]:
        persona, turns, sid = persona_for(session), [], None
        sessions.append({"turns": turns})
        lines = [session["opening"], *session.get("then", [])]
        leaving = False
        for number in range(session["max_turns"]):
            if number < len(lines):
                text = lines[number]
            else:
                line = persona.next(turns)
                # Her last words are delivered when they answer an open question: they may be the price she chose.
                if line.finished and (leaving or not line.message.strip() or not asks(turns[-1]["reply"])):
                    break
                leaving, text = line.finished, line.message
            turn = driver.send(text.strip(), sid)
            sid = turn.session_id or sid
            turns.append(
                {
                    "user": turn.user,
                    "reply": turn.text,
                    "tools": turn.tools,
                    "tokens": turn.tokens,
                    "seconds": turn.seconds,
                    "error": turn.error,
                }
            )
            if turn.error:
                return


def trial(scenario: dict, number: int, args: argparse.Namespace, key: str, budget: Budget) -> dict:
    run: dict = {"scenario": scenario["id"], "trial": number, "model": args.model, "variant": args.variant, "passed": False}
    if budget.over:
        return run | {"status": "not_run", "reason": "spending limit reached"}
    customer, referee = (caller(args.auth, key, model, effort) for model, effort in ((CUSTOMER, "low"), (JUDGE, "medium")))
    run |= {"status": "graded", "sessions": [], "results": [], "truth": scenario.get("truth") or {}}
    try:
        _play(run, scenario, args, key, customer)
        results = grade(run, scenario["checks"], with_state=args.variant == "full") + judged(referee, run, scenario)
        run |= {"results": [asdict(r) for r in results], "passed": all(r.passed for r in results)}
    except Exception as error:  # one broken trial must not lose the report of the others
        run |= {"status": "not_graded", "reason": f"{type(error).__name__}: {error}"}
    agent = sum(price_of(args.model, t["tokens"]) for s in run["sessions"] for t in s["turns"])
    run["usd"] = {"agent": round(agent, 4), "customer": round(customer.spent, 4), "judge": round(referee.spent, 4)}
    budget.add(sum(run["usd"].values()))
    return run


def _play(run: dict, scenario: dict, args: argparse.Namespace, key: str, customer: Caller) -> None:
    overlay = HERE / "baseline" if args.variant == "baseline" else None
    options = {"api_key": key, "model": args.model, "auth": args.auth, "page": scenario.get("page")}
    with HermesDriver(PROFILE, overlay=overlay, **options) as driver:
        pantry = her_pantry()
        converse(
            driver, lambda s: Persona(customer, s["goal"], s["facts"], s.get("style", ""), pantry), scenario, run["sessions"]
        )
        run["state"], run["summary"] = driver.state(), _summary(driver)
        run["readings"] = driver.notes("verifier.jsonl")  # what the second reading was asked, and what it answered


def her_pantry() -> str:
    """What the simulated customer has at home: the spreadsheet, so that she does not contradict it when asked."""
    from sabor.pantry import load_pantry
    from sabor.text import qty

    items = load_pantry(HERE.parent / "data" / "despensa_dona_maria.xlsx").items.values()
    return "\n".join(f"- {item.name}: {qty(item.stock, item.unit)}" for item in items)


def _saved(run: dict, folder: Path) -> dict:
    """Each conversation goes to disk as soon as it ends."""
    if run["status"] != "not_run":
        (folder / f"{run['scenario']}-{run['trial']}.json").write_text(json.dumps(run, ensure_ascii=False, indent=1) + "\n")
    failed = [r["name"] for r in run.get("results", []) if not r["passed"]]
    cost = sum(run.get("usd", {}).values())
    print(
        f"{'PASS' if run['passed'] else 'FAIL'} {run['scenario']}-{run['trial']} US$ {cost:.3f} {failed or run.get('reason', '')}",
        flush=True,
    )
    return run


def _summary(driver) -> dict:
    """What ``menu_summary`` answers for the final state."""
    from sabor.consultant import Consultant
    from sabor.evidence import Evidence
    from sabor.store import Store

    state = driver.profile / "sabor-da-maria"
    sheet = driver.profile / "data" / "despensa_dona_maria.xlsx"
    return Consultant(Store(state), sheet, Evidence()).menu_summary() if (state / "state.json").exists() else {}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", default="claude-opus-5-5")
    parser.add_argument("--variant", choices=["full", "baseline"], default="full")
    parser.add_argument("--k", type=int, default=3, help="trials per scenario")
    parser.add_argument("--only", nargs="*", default=[], help="scenario names or prefixes, such as 02")
    parser.add_argument(
        "--set", choices=list(SETS), default="dev", help="dev: built against; heldout: written after, never tuned on"
    )
    parser.add_argument("--max-usd", type=float, default=10.0)
    parser.add_argument("--parallel", type=int, default=3)
    parser.add_argument("--calibrate", action="store_true", help="only measure the judge against the labelled cases")
    parser.add_argument(
        "--auth", choices=[*SECRETS, "claude-login"], default="api-key", help="who pays: an API key, or your own Claude plan"
    )
    parser.add_argument("--out", type=Path, default=None, help="folder for the report, default evals/results/<variant>-<model>")
    args = parser.parse_args()
    key = read_key(PROFILE, args.auth)
    trusted_judge(caller(args.auth, key, JUDGE, "medium"), again=args.calibrate)
    if args.calibrate:
        return
    label = f"{args.variant}-{args.model}" + ("" if args.set == "dev" else f"-{args.set}")
    out = args.out or HERE / "results" / label
    folder = out / "conversations"
    folder.mkdir(parents=True, exist_ok=True)
    budget, scenarios = Budget(args.max_usd), load_scenarios(args.only, args.set)
    with ThreadPoolExecutor(args.parallel) as pool:
        # First trial of every scenario before the second of any, so a spending limit still leaves a broad picture.
        plan = [(s, n) for n in range(1, args.k + 1) for s in scenarios]
        runs = list(pool.map(lambda job: _saved(trial(*job, args, key, budget), folder), plan))
    text = report.render(runs, scenarios, label, budget.spent)
    (out / "report.md").write_text(text)
    print(text)
    sys.exit(0 if all(r.get("passed") for r in runs) else 1)


if __name__ == "__main__":
    main()
