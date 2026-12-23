"""Plays a saved conversation in the terminal, the way it happened, without calling any model.

    python -m evals.replay evals/results/<run>/conversations/02-forno-quebrado-1.json
    python -m evals.replay --speed 0 <file> [<file> ...]      no pauses, to read or to paste
    asciinema rec -c "python -m evals.replay <file>" demo.cast
    python -m evals.replay --story docs/demo/roteiro.yaml --from <folder with the .json files>

Every word on the screen comes from the file: what the simulated customer wrote, which tools the agent called and whether each call was
refused, and what the agent answered. The only thing left out is the wait between the messages.

A story shows chosen messages of several conversations, with a card before each one. It says on the screen how many messages it cut and what
the evaluation said about the whole conversation. A cut never hides an answer: when it falls between a question and its answer, the missing
side is quoted on the screen. `evals.video` draws the same story as a video.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import textwrap
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import yaml

HERE = Path(__file__).parent
WIDTH = 96
WORDS_PER_MINUTE = 240
SHORTEST_PAUSE = 1.8
SKIM = 2.0  # how much faster the messages listed under `skim` go by
QUOTE = 220  # characters of a quoted answer before it is shortened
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


def tool_names(calls: list[dict]) -> str:
    counts: dict[str, int] = {}
    for call in calls:
        if call.get("name") != "skill_view":
            counts[call["name"]] = counts.get(call["name"], 0) + 1
    return ", ".join(f"{name} ×{n}" if n > 1 else name for name, n in counts.items())


def tool_lines(calls: list[dict]) -> list[str]:
    """The tools of one answer on one line, and one more line for each call that a tool refused."""
    names = tool_names(calls)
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


@dataclass
class Scene:
    """One step of a chapter: a message, a cut, or the start of another day."""

    kind: str  # "turn", "cut" or "day"
    turn: dict = field(default_factory=dict)
    skim: bool = False
    count: int = 0
    notes: list[str] = field(default_factory=list)


def questions(text: str) -> str:
    return " ".join(q.strip() for q in re.findall(r"[^.!?\n]*\?", text))


def shortened(text: str) -> str:
    """The first sentences of a message, whole, and a mark when something was left out."""
    text = " ".join(text.split())
    if len(text) <= QUOTE:
        return text
    kept = ""
    for sentence in re.split(r"(?<=[.!?]) ", text):
        if kept and len(kept) + len(sentence) > QUOTE:
            break
        kept = f"{kept} {sentence}".strip()
    return f"{kept} (…)"


def scenes(chapter: dict, run: dict) -> Iterator[Scene]:
    """The chosen messages in order. Where a cut separates a question from its answer, the cut quotes the side that is missing."""
    every = [(f"{s}.{t}", turn) for s, talk in enumerate(run["sessions"], 1) for t, turn in enumerate(talk["turns"], 1)]
    wanted, skim = ([str(turn) for turn in chapter.get(key, [])] for key in ("turns", "skim"))
    if missing := [turn for turn in [*wanted, *skim] if turn not in dict(every)]:
        raise ValueError(f"{chapter['file']} has no message {', '.join(missing)}")
    shown = "\n".join(f"{turn['user']}\n{turn['reply']}" for place, turn in every if place in wanted)
    if missing := [mark for mark in chapter.get("mark", []) if mark not in shown]:
        raise ValueError(f"{chapter['file']} does not show the marked words: {'; '.join(missing)}")

    def same_day(one: int, other: int) -> bool:
        return every[one][0].split(".")[0] == every[other][0].split(".")[0]

    def cut_between(first: int, last: int) -> Scene:
        """The cut of the messages from `first` to `last`, both cut."""
        notes = []
        if first > 0 and same_day(first - 1, first) and questions(every[first - 1][1]["reply"]):
            notes.append(f"Ela respondeu: “{shortened(every[first][1]['user'])}”")
        if last + 1 < len(every) and same_day(last, last + 1) and (asked := questions(every[last][1]["reply"])):
            notes.append(f"A consultora perguntou: “{asked}”")
        return Scene("cut", count=last - first + 1, notes=notes)

    start, day = 0, "1"
    for index, (place, turn) in enumerate(every):
        if place not in wanted:
            continue
        if place.split(".")[0] != day:
            day = place.split(".")[0]
            first = next(i for i, (other, _) in enumerate(every) if other.split(".")[0] == day)
            if first > start:
                yield cut_between(start, first - 1)
            yield Scene("day")
            start = first
        if index > start:
            yield cut_between(start, index - 1)
        yield Scene("turn", turn=turn, skim=place in skim)
        start = index + 1
    if start < len(every):
        yield cut_between(start, len(every) - 1)


def cut_text(scene: Scene) -> str:
    return f"(… {scene.count} {'mensagem cortada' if scene.count == 1 else 'mensagens cortadas'})"


def load(folder: Path, chapter: dict) -> dict:
    return json.loads((folder / f"{chapter['file']}.json").read_text(encoding="utf-8"))


def tell(story: dict, folder: Path, screen: Screen) -> None:
    card([*story["opening"], "⚙ é ferramenta chamada. ✗ é ferramenta que recusou, com o motivo."], screen)
    for number, chapter in enumerate(story["chapters"], 1):
        run = load(folder, chapter)
        steps = list(scenes(chapter, run))
        card([f"{number}. {chapter['title']}", chapter["look"]], screen)
        for scene in steps:
            if scene.kind == "day":
                screen.line(f"\n{YELLOW}── outro dia ──{RESET}", after=1.0)
            elif scene.kind == "cut":
                screen.line(f"\n{DIM}  {cut_text(scene)}{RESET}", after=0.8)
                for note in scene.notes:
                    for line in wrapped(note):
                        screen.line(f"{DIM}{line}{RESET}")
                    screen.pause(reading_time(note))
            else:
                show_turn(scene.turn, screen, reading_time(scene.turn["reply"]) / (SKIM if scene.skim else 1))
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
