"""Runs the scenarios on the real Hermes and grades them.

    python -m evals.run --k 3 --max-usd 10
    python -m evals.run --variant baseline --only 02-forno-quebrado --k 3

Each run spends real money on the agent, the simulated customer and the judge. It stops when ``--max-usd`` is reached and
the report says which trials did not happen.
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
from .driver import HermesDriver, price_of
from .graders import grade
from .judge import as_results, calibrate, judge, questions_of, transcript
from .model import Caller, Refused
from .persona import Persona

HERE = Path(__file__).resolve().parent
PROFILE = Path(os.environ.get("SABOR_PROFILE", Path.home() / ".hermes" / "profiles" / "sabor"))
JUDGE, CUSTOMER = "claude-sonnet-5-5", "claude-haiku-5-5"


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


def load_scenarios(only: list[str]) -> list[dict]:
    files = sorted((HERE / "scenarios").glob("*.yaml"))
    chosen = [f for f in files if not only or any(f.stem.startswith(name) for name in only)]
    if not chosen:
        raise SystemExit(f"no scenario matches {only}; there are {[f.stem for f in files]}")
    return [{"id": f.stem} | yaml.safe_load(f.read_text()) for f in chosen]


def read_key(profile: Path) -> str:
    """From the environment or the ``.env`` of the installed profile. It is never printed."""
    if key := os.environ.get("ANTHROPIC_API_KEY"):
        return key
    env = profile / ".env"
    found = re.search(r"^ANTHROPIC_API_KEY=['\"]?([^'\"\s]+)", env.read_text(), re.MULTILINE) if env.exists() else None
    if not found:
        raise SystemExit(f"set ANTHROPIC_API_KEY, or fill it in {env}")
    return found.group(1)


def converse(driver, persona_for, scenario: dict) -> list[dict]:
    """Play every session. Fixed lines come first, then the simulated customer speaks for herself."""
    sessions = []
    for session in scenario["sessions"]:
        persona, turns, sid = persona_for(session), [], None
        lines = [session["opening"], *session.get("then", [])]
        for number in range(session["max_turns"]):
            if number < len(lines):
                text = lines[number]
            else:
                line = persona.next(turns)
                if line.finished:
                    break
                text = line.message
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
                break
        sessions.append({"turns": turns})
    return sessions


def trial(scenario: dict, number: int, args: argparse.Namespace, key: str, budget: Budget) -> dict:
    name = f"{scenario['id']}-{number}"
    if budget.over:
        return {"scenario": scenario["id"], "trial": number, "status": "not_run", "reason": "spending limit reached"}
    customer, referee = Caller(key, CUSTOMER), Caller(key, JUDGE, effort="medium")
    overlay = HERE / "baseline" if args.variant == "baseline" else None
    run: dict = {"scenario": scenario["id"], "trial": number, "model": args.model, "variant": args.variant, "status": "graded"}
    with HermesDriver(PROFILE, overlay=overlay, api_key=key, model=args.model) as driver:
        try:
            run["sessions"] = converse(driver, lambda s: Persona(customer, s["goal"], s["facts"], s.get("style", "")), scenario)
        except (Refused, OSError, ValueError) as error:
            run |= {"status": "not_graded", "reason": f"{type(error).__name__}: {error}", "sessions": run.get("sessions", [])}
        run["state"], run["summary"] = driver.state(), _summary(driver)
    results = []
    if run["status"] == "graded":
        results = grade(run, scenario["checks"], with_state=args.variant == "full")
        try:
            results += as_results(judge(referee, transcript(run), questions_of(scenario["judge"])))
        except Refused as error:
            run |= {"status": "not_graded", "reason": str(error)}
    agent = sum(price_of(args.model, t["tokens"]) for s in run["sessions"] for t in s["turns"])
    run["usd"] = {"agent": round(agent, 4), "customer": round(customer.spent, 4), "judge": round(referee.spent, 4)}
    budget.add(sum(run["usd"].values()))
    run["results"] = [asdict(r) for r in results]
    run["passed"] = run["status"] == "graded" and all(r.passed for r in results)
    (args.raw / f"{name}.json").write_text(json.dumps(run, ensure_ascii=False, indent=1))
    failed = [r.name for r in results if not r.passed]
    print(
        f"{'PASS' if run['passed'] else 'FAIL'} {name} US$ {sum(run['usd'].values()):.3f} {failed or run.get('reason', '')}",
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
    parser.add_argument("--max-usd", type=float, default=10.0)
    parser.add_argument("--parallel", type=int, default=3)
    parser.add_argument("--calibrate", action="store_true", help="only measure the judge against the labelled cases")
    parser.add_argument("--out", type=Path, default=None, help="folder for the report, default evals/results/<variant>-<model>")
    args = parser.parse_args()
    key = read_key(PROFILE)
    if args.calibrate:
        outcome = calibrate(Caller(key, JUDGE, effort="medium"), HERE / "calibration" / "cases.yaml")
        (HERE / "results" / "judge-calibration.json").write_text(json.dumps(outcome, ensure_ascii=False, indent=1))
        print(f"judge agreed on {outcome['agreed']} of {outcome['cases']}; false passes: {outcome['false_passes']}")
        return
    label = f"{args.variant}-{args.model}"
    args.out = args.out or HERE / "results" / label
    args.raw = args.out / "conversations"
    args.raw.mkdir(parents=True, exist_ok=True)
    budget, scenarios = Budget(args.max_usd), load_scenarios(args.only)
    with ThreadPoolExecutor(args.parallel) as pool:
        # First trial of every scenario before the second of any, so a spending limit still leaves a broad picture.
        jobs = [pool.submit(trial, s, n, args, key, budget) for n in range(1, args.k + 1) for s in scenarios]
        runs = [job.result() for job in jobs]
    text = report.render(runs, scenarios, label, budget.spent)
    (args.out / "report.md").write_text(text)
    print(text)
    sys.exit(0 if all(r.get("passed") for r in runs) else 1)


if __name__ == "__main__":
    main()
