"""Plays a saved conversation in the terminal, the way it happened, without calling any model.

    python -m evals.replay evals/results/<run>/conversations/02-forno-quebrado-1.json
    python -m evals.replay --speed 0 <file> [<file> ...]      no pauses, to read or to paste
    asciinema rec -c "python -m evals.replay <file>" demo.cast
    python -m evals.replay --story docs/demo/roteiro.yaml --from <folder with the .json files>

Every word on the screen comes from the file: what the simulated customer wrote, which tools the agent called and whether each call was
refused, and what the agent answered. The only thing left out is the wait between the messages.

A story shows chosen messages of several conversations, with a card before each one. It says on the screen how many messages it cut and what
the evaluation said about the whole conversation.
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
WORDS_PER_MINUTE = 240
SHORTEST_PAUSE = 1.8
CLEAR = "\033[2J\033[H"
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


def reading_time(text: str) -> float:
    return max(SHORTEST_PAUSE, len(text.split()) * 60 / WORDS_PER_MINUTE)


def show_turn(turn: dict, screen: Screen, pause: float | None = None) -> None:
    screen.line(f"\n{BOLD}Dona Maria{RESET}")
    screen.typed(turn["user"])
    screen.pause(0.6)
    for line in tool_lines(turn.get("tools", [])):
        screen.line(line, after=0.5)
    screen.line(f"{BOLD}{CYAN}Consultora{RESET}")
    lines = wrapped(turn["reply"])
    each = 0.22 if pause is None else pause / max(1, len(lines))
    for line in lines:
        screen.line(line, after=each)
    screen.pause(SHORTEST_PAUSE)


def verdict_of(run: dict) -> str:
    failed = [r["name"] for r in run.get("results", []) if not r["passed"]]
    checks = len(run.get("results", []))
    return f"{RED}falhou em: {', '.join(failed)}{RESET}" if failed else f"{GREEN}passou em {checks} de {checks} checagens{RESET}"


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
            show_turn(turn, screen)
    screen.line(f"\n{DIM}resultado da avaliação:{RESET} {verdict_of(run)}", after=3.0)


def card(lines: list[str], screen: Screen, clear: bool = True) -> None:
    """The first line is the title. The rest says what to look at."""
    title, *rest = lines
    screen.line(f"{CLEAR if clear else ''}{BOLD}{CYAN}{'─' * WIDTH}{RESET}")
    screen.line(f"{BOLD}{title}{RESET}\n")
    for text in rest:
        for line in wrapped(text, ""):
            screen.line(line)
    screen.line(f"{BOLD}{CYAN}{'─' * WIDTH}{RESET}", after=reading_time(" ".join(lines)) + 1)


def cut(count: int, screen: Screen) -> None:
    if count:
        screen.line(f"\n{DIM}  (… {count} {'mensagem cortada' if count == 1 else 'mensagens cortadas'}){RESET}", after=0.8)


def tell(story: dict, folder: Path, screen: Screen) -> None:
    card(story["opening"], screen)
    for number, chapter in enumerate(story["chapters"], 1):
        run = json.loads((folder / f"{chapter['file']}.json").read_text(encoding="utf-8"))
        wanted = [str(turn) for turn in chapter["turns"]]
        turns = {f"{s}.{t}": turn for s, talk in enumerate(run["sessions"], 1) for t, turn in enumerate(talk["turns"], 1)}
        if missing := [turn for turn in wanted if turn not in turns]:
            raise ValueError(f"{chapter['file']} has no message {', '.join(missing)}")
        card([f"{number}. {chapter['title']}", chapter["look"]], screen)
        skipped, session = 0, "1"
        for place, turn in turns.items():
            if place not in wanted:
                skipped += 1
                continue
            if place.split(".")[0] != session:
                session = place.split(".")[0]
                screen.line(f"\n{YELLOW}── outro dia ──{RESET}", after=1.0)
            cut(skipped, screen)
            skipped = 0
            show_turn(turn, screen, reading_time(turn["reply"]))
        cut(skipped, screen)
        screen.line(
            f"\n{DIM}{chapter['file']}, {run.get('model', '')}. resultado da avaliação da conversa inteira:{RESET} {verdict_of(run)}",
            after=3.0,
        )
    card(story["closing"], screen)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--story", type=Path, help="a file that says which messages of which conversations to show")
    parser.add_argument("--from", dest="folder", type=Path, default=Path("."), help="where the conversations of the story are")
    parser.add_argument("--speed", type=float, default=1.0, help="2 plays twice as fast; 0 prints without pauses")
    args = parser.parse_args()
    screen = Screen(args.speed)
    if args.story:
        tell(yaml.safe_load(args.story.read_text(encoding="utf-8")), args.folder, screen)
    elif not args.files:
        parser.error("give a conversation file or a --story")
    for file in args.files:
        play(json.loads(file.read_text(encoding="utf-8")), screen)
        screen.line()


if __name__ == "__main__":
    main()
