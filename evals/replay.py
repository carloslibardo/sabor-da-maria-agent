"""Plays a saved conversation in the terminal, the way it happened, without calling any model.

    python -m evals.replay evals/results/<run>/conversations/02-forno-quebrado-1.json
    python -m evals.replay --speed 0 <file> [<file> ...]      no pauses, to read or to paste
    asciinema rec -c "python -m evals.replay <file>" demo.cast

Every word on the screen comes from the file: what the simulated customer wrote, which tools the agent called and whether each call was
refused, and what the agent answered. The only thing left out is the wait between the messages.
"""

from __future__ import annotations

import argparse
import json
import sys
import textwrap
import time
from pathlib import Path

import yaml

HERE = Path(__file__).parent
WIDTH = 96
BOLD, DIM, GREEN, YELLOW, RED, CYAN, RESET = "\033[1m", "\033[2m", "\033[32m", "\033[33m", "\033[31m", "\033[36m", "\033[0m"


def scenario_of(run: dict) -> dict:
    for folder in ("scenarios", "heldout"):
        path = HERE / folder / f"{run['scenario']}.yaml"
        if path.exists():
            return yaml.safe_load(path.read_text(encoding="utf-8"))
    return {}


def refusal(call: dict) -> str:
    """The reason a tool gave for refusing a call, or nothing."""
    try:
        output = json.loads(call.get("output") or "{}")
    except ValueError:
        return ""
    return str(output.get("erro", "recusou")) if isinstance(output, dict) and output.get("ok") is False else ""


def tool_lines(calls: list[dict]) -> list[str]:
    """The tools of one answer on one line, and one more line for each call that a tool refused."""
    counts: dict[str, int] = {}
    for call in calls:
        if call.get("name") != "skill_view":
            counts[call["name"]] = counts.get(call["name"], 0) + 1
    names = ", ".join(f"{name} ×{n}" if n > 1 else name for name, n in counts.items())
    lines = textwrap.wrap(names, WIDTH - 4, initial_indent=f"  {DIM}⚙ ", subsequent_indent="    ")
    lines = [line + RESET for line in lines]
    return lines + [f"  {RED}✗ {c['name']}{RESET}{DIM} recusou: {why[: WIDTH - 30]}{RESET}" for c in calls if (why := refusal(c))]


def wrapped(text: str, indent: str = "  ") -> list[str]:
    lines = []
    for paragraph in text.splitlines():
        lines += textwrap.wrap(paragraph, WIDTH - len(indent), initial_indent=indent, subsequent_indent=indent) or [""]
    return lines


class Screen:
    def __init__(self, speed: float, out=sys.stdout) -> None:
        self.speed, self.out = speed, out

    def pause(self, seconds: float) -> None:
        if self.speed:
            time.sleep(seconds / self.speed)

    def line(self, text: str = "", after: float = 0.0) -> None:
        self.out.write(text + "\n")
        self.out.flush()
        self.pause(after)

    def typed(self, text: str) -> None:
        for line in wrapped(text):
            for char in line:
                self.out.write(char)
                self.out.flush()
                self.pause(0.012)
            self.line()


def play(run: dict, screen: Screen) -> None:
    scenario = scenario_of(run)
    screen.line(f"{BOLD}{CYAN}{'─' * WIDTH}{RESET}")
    screen.line(f"{BOLD}{scenario.get('title', run['scenario'])}{RESET}")
    for line in wrapped(" ".join(str(scenario.get("why", "")).split()), ""):
        screen.line(f"{DIM}{line}{RESET}")
    model = run.get("model", "")
    screen.line(
        f"{DIM}conversa gravada: {run['scenario']}, tentativa {run.get('trial', 1)}{', ' + model if model else ''}{RESET}"
    )
    screen.line(f"{BOLD}{CYAN}{'─' * WIDTH}{RESET}", after=2.5)
    for number, session in enumerate(run["sessions"], 1):
        if len(run["sessions"]) > 1:
            screen.line(f"\n{YELLOW}── conversa {number}{' (outro dia)' if number > 1 else ''} ──{RESET}", after=1.0)
        for turn in session["turns"]:
            screen.line(f"\n{BOLD}Dona Maria{RESET}")
            screen.typed(turn["user"])
            screen.pause(0.6)
            for line in tool_lines(turn.get("tools", [])):
                screen.line(line, after=0.5)
            screen.line(f"{BOLD}{CYAN}Consultora{RESET}")
            for line in wrapped(turn["reply"]):
                screen.line(line, after=0.22)
            screen.pause(1.8)
    failed = [r["name"] for r in run.get("results", []) if not r["passed"]]
    checks = len(run.get("results", []))
    verdict = (
        f"{GREEN}passou em {checks} de {checks} checagens{RESET}" if not failed else f"{RED}falhou em: {', '.join(failed)}{RESET}"
    )
    screen.line(f"\n{DIM}resultado da avaliação:{RESET} {verdict}", after=3.0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--speed", type=float, default=1.0, help="2 plays twice as fast; 0 prints without pauses")
    args = parser.parse_args()
    screen = Screen(args.speed)
    for file in args.files:
        play(json.loads(file.read_text(encoding="utf-8")), screen)
        screen.line()


if __name__ == "__main__":
    main()
