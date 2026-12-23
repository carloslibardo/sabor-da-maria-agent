"""Draws a story of saved conversations as a video: the use case on the left, the conversation on the right. No model is called.

    python -m evals.video --story docs/demo/roteiro.yaml --from <folder with the .json files> --out docs/demo/demo.mp4
    python -m evals.video ... --only 1 --out /tmp/case-1.mp4      one chapter, to check a change

The messages, the cuts and the quotes come from `evals.replay`, so the video and the terminal never tell different stories. Needs Pillow and
ffmpeg. Each chapter is drawn by its own process, and only the frames that change are drawn and encoded, so the frame rate is variable.
"""

from __future__ import annotations

import argparse
import functools
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFont

from evals import replay

W, H, FPS = 1920, 1080, 30
PANEL = 640  # width of the use case panel
LEFT, RIGHT, TOP, BOTTOM = PANEL + 60, W - 60, 50, H - 50
BUBBLE = 980  # widest bubble
WORDS_PER_MINUTE = 360  # cards and the paragraphs with marked words
PASSING = 750  # quotes and the other paragraphs, which only give the context
SHORTEST = 0.5
STEPS = 6  # frames of the movement when a message comes in
WORKERS = 2  # each encoder takes a few hundred MB
STILL = 0.5  # seconds: a still picture is repeated this often, so that jumping in the player works

NIGHT, PLUM, CREAM, INK, GREY = "#2A1A2E", "#46304B", "#FBF4EA", "#2B2330", "#7D7282"
MUSTARD, HERS, HERS_MARK, OURS, OURS_MARK = "#F6B93B", "#FFE2A0", "#FFB52E", "#FFFFFF", "#FFE169"
RED, RED_SOFT, GREEN, SOFT = "#C0392B", "#FBE3DF", "#7BD389", "#EFE5D8"

LEGEND = (
    "Em amarelo, o destaque é da edição. As ferramentas chamadas aparecem em cinza, e a que recusou, em vermelho, com o motivo."
)

# (file, index inside the file) for each weight. The first that exists is used.
FONTS = {
    "regular": [("/System/Library/Fonts/Avenir Next.ttc", 5), ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 0)],
    "bold": [("/System/Library/Fonts/Avenir Next.ttc", 0), ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 0)],
    "heavy": [("/System/Library/Fonts/Avenir Next.ttc", 8), ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 0)],
}


@functools.cache
def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    for path, index in FONTS[weight]:
        if Path(path).exists():
            return ImageFont.truetype(path, size, index=index)
    raise FileNotFoundError(f"no font for {weight}: add one to FONTS in {__file__}")


def wrap(text: str, face: ImageFont.FreeTypeFont, width: int) -> list[tuple[int, str]]:
    """The lines of a text, each with the place in the text where it starts."""
    lines, offset = [], 0
    for paragraph in text.replace("R$ ", "R$\u00a0").split("\n"):  # an amount never breaks in two lines
        start = place = 0
        for word in paragraph.split(" "):
            end = place + len(word)
            if place > start and face.getlength(paragraph[start:end]) > width:
                lines.append((offset + start, paragraph[start : place - 1]))
                start = place
            place = end + 1
        lines.append((offset + start, paragraph[start:]))
        offset += len(paragraph) + 1
    return lines


def write(draw, xy, text, face, fill, width, leading, marks=(), mark_fill=None) -> int:
    """Writes wrapped text, with the marked words on a coloured strip, and returns the height used."""
    spans = [(at, at + len(m)) for m in marks if (at := text.find(m)) >= 0]
    x, y = xy
    for start, line in wrap(text, face, width):
        for a, b in spans:
            a, b = max(a, start) - start, min(b, start + len(line)) - start
            if a < b:
                left, right = x + face.getlength(line[:a]), x + face.getlength(line[:b])
                draw.rounded_rectangle((left - 5, y, right + 5, y + leading - 3), 8, fill=mark_fill)
        draw.text((x, y + leading // 2), line, font=face, fill=fill, anchor="lm")
        y += leading
    return y - xy[1]


def box(
    text, *, face, fill, ink, side, width=BUBBLE, leading=42, pad=(26, 18), marks=(), mark_fill=None, label=""
) -> Image.Image:
    """One row of the conversation, as wide as the conversation, with the bubble on its side."""
    lines = wrap(text, face, width - 2 * pad[0])
    wide = int(max(face.getlength(line) for _, line in lines)) + 2 * pad[0]
    head = 38 if label else 0
    row = Image.new("RGBA", (RIGHT - LEFT, head + len(lines) * leading + 2 * pad[1]), (0, 0, 0, 0))
    draw = ImageDraw.Draw(row)
    x = {"left": 0, "right": row.width - wide, "centre": (row.width - wide) // 2}[side]
    if label:
        anchor, at = ("rm", row.width - 8) if side == "right" else ("lm", 8)
        draw.text((at, 16), label, font=font("bold", 24), fill=GREY, anchor=anchor)
    draw.rounded_rectangle((x, head, x + wide - 1, row.height - 1), 24, fill=fill)
    write(draw, (x + pad[0], head + pad[1]), text, face, ink, width - 2 * pad[0], leading, marks, mark_fill)
    return row


def reading_time(text: str, pace: int | None = None) -> float:
    pace = pace or WORDS_PER_MINUTE
    return max(SHORTEST, len(text.split()) * 60 / pace)


class Film:
    """Keeps each drawn frame once, with how long it stays on the screen."""

    def __init__(self, folder: Path) -> None:
        self.folder, self.frames = folder, []

    def show(self, image: Image.Image, seconds: float) -> None:
        name = f"{len(self.frames):05d}.jpg"
        image.convert("RGB").save(self.folder / name, quality=95, subsampling=0)
        self.frames.append((name, max(1, round(seconds * FPS))))

    def hold(self, seconds: float) -> None:
        name, count = self.frames[-1]
        self.frames[-1] = (name, count + max(1, round(seconds * FPS)))

    def fade(self, before: Image.Image, after: Image.Image, steps: int = 8) -> None:
        for step in range(1, steps):
            self.show(Image.blend(before, after, step / steps), 1 / FPS)

    def save(self, out: Path) -> float:
        lines, still = [], round(STILL * FPS)
        for name, count in self.frames:
            for left in range(count, 0, -still):
                lines.append(f"file '{name}'\nduration {min(left, still) / FPS:.6f}")
        (self.folder / "list.txt").write_text("\n".join([*lines, f"file '{self.frames[-1][0]}'"]), encoding="utf-8")
        total = sum(count for _, count in self.frames)
        command = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", str(self.folder / "list.txt")]
        command += ["-fps_mode", "vfr", "-pix_fmt", "yuv420p", "-video_track_timescale", "15360", "-c:v", "libx264"]
        command += ["-preset", "veryfast", "-crf", "23", "-tune", "animation", "-g", "60", "-threads", "2", str(out)]
        subprocess.run(command, check=True)
        return total / FPS


def text_card(title: str, rest: list[str]) -> Image.Image:
    image = Image.new("RGB", (W, H), NIGHT)
    draw = ImageDraw.Draw(image)
    y = 190
    draw.rectangle((160, y, 260, y + 10), fill=MUSTARD)
    y += 50 + write(draw, (160, y + 40), title, font("heavy", 76), "#FFFFFF", W - 320, 92) + 40
    for text in rest:
        y += write(draw, (160, y), text, font("regular", 38), "#E9DFEC", W - 320, 54) + 26
    return image


def case_card(number: int, count: int, chapter: dict) -> Image.Image:
    image = Image.new("RGB", (W, H), NIGHT)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 560, H), fill=MUSTARD)
    draw.text((280, 250), "CASO", font=font("heavy", 72), fill=NIGHT, anchor="mm")
    draw.text((280, 520), str(number), font=font("heavy", 460), fill=NIGHT, anchor="mm")
    draw.text((280, 830), f"de {count}", font=font("bold", 52), fill=NIGHT, anchor="mm")
    title, look = font("heavy", 92), font("regular", 44)
    tall = len(wrap(chapter["title"], title, 1180)) * 108 + 50 + len(wrap(chapter["look"], look, 1180)) * 62
    y = (H - tall) // 2
    y += write(draw, (650, y), chapter["title"], title, "#FFFFFF", 1180, 108) + 50
    write(draw, (650, y), chapter["look"], look, "#E9DFEC", 1180, 62)
    return image


class Chat:
    """The conversation screen: the use case stays on the left while the messages come in on the right."""

    def __init__(self, film: Film, number: int, count: int, chapter: dict) -> None:
        self.film, self.marks = film, chapter.get("mark", [])
        self.rows: list[tuple[Image.Image, int]] = []
        self.height, self.skim = 0, False
        self.base = Image.new("RGB", (W, H), CREAM)
        draw = ImageDraw.Draw(self.base)
        draw.rectangle((0, 0, PANEL, H), fill=NIGHT)
        draw.rounded_rectangle((56, 60, 296, 126), 33, fill=MUSTARD)
        draw.text((176, 93), f"CASO {number} de {count}", font=font("heavy", 32), fill=NIGHT, anchor="mm")
        y = 176 + write(draw, (56, 176), chapter["title"], font("heavy", 58), "#FFFFFF", PANEL - 100, 70) + 34
        draw.rectangle((56, y, 136, y + 8), fill=MUSTARD)
        draw.text((56, y + 58), "O QUE OLHAR", font=font("bold", 24), fill=MUSTARD, anchor="lm")
        write(draw, (56, y + 86), chapter["look"], font("regular", 32), "#E9DFEC", PANEL - 112, 46)
        step = (PANEL - 112) / count
        for i in range(count):
            draw.rounded_rectangle(
                (56 + i * step, H - 66, 56 + (i + 1) * step - 8, H - 56), 5, fill=MUSTARD if i < number else PLUM
            )

    def draw(self, scroll: float, fresh: float = 1.0) -> Image.Image:
        image, y = self.base.copy(), TOP - scroll
        for index, (row, gap) in enumerate(self.rows):
            y += gap
            if y + row.height > 0 and y < H:
                last = index == len(self.rows) - 1 and fresh < 1
                mask = row.getchannel("A").point(lambda a: int(a * fresh)) if last else row
                image.paste(row, (LEFT, int(y + (24 * (1 - fresh) if last else 0))), mask)
            y += row.height
        if self.skim:
            draw = ImageDraw.Draw(image)
            draw.rounded_rectangle((W - 236, 20, W - 24, 66), 23, fill=NIGHT)
            draw.polygon([(W - 214, 32), (W - 214, 54), (W - 198, 43)], fill=MUSTARD)
            draw.polygon([(W - 198, 32), (W - 198, 54), (W - 182, 43)], fill=MUSTARD)
            draw.text((W - 170, 43), "acelerado", font=font("bold", 26), fill="#FFFFFF", anchor="lm")
        return image

    def add(self, row: Image.Image, seconds: float, gap: int = 14) -> None:
        def scroll() -> float:
            return max(0, self.height - (BOTTOM - TOP))

        before = scroll()
        self.rows.append((row, gap))
        self.height += gap + row.height
        for step in range(1, STEPS + 1):
            eased = 1 - (1 - step / STEPS) ** 3
            self.film.show(self.draw(before + (scroll() - before) * eased, eased), 1 / FPS)
        self.film.hold(seconds)

    def time_for(self, text: str) -> float:
        """Slow where the marked words are, quick in the rest, and quicker still in the messages that the story skims."""
        pace = WORDS_PER_MINUTE if any(mark in text for mark in self.marks) else PASSING
        return reading_time(text, pace) / (replay.SKIM if self.skim else 1)

    def turn(self, turn: dict, skim: bool) -> None:
        self.skim = skim
        said = turn["user"].strip()
        look = {"face": font("regular", 30), "ink": INK, "marks": self.marks}
        hers = box(said, fill=HERS, side="right", mark_fill=HERS_MARK, label="Dona Maria", **look)
        self.add(hers, self.time_for(said), gap=30)
        small = {"face": font("regular", 22), "side": "left", "leading": 30, "pad": (18, 9)}
        if names := replay.tool_names(turn.get("tools", [])):
            self.add(box(f"ferramentas: {names}", fill=SOFT, ink=GREY, **small), 0.3)
        for call in turn.get("tools", []):
            if why := replay.refusal(call):
                self.add(box(f"{call['name']} recusou: {why}", fill=RED_SOFT, ink=RED, **small), self.time_for(why), gap=8)
        label = "Consultora"
        for part in turn["reply"].strip().split("\n\n"):
            row = box(part, fill=OURS, side="left", mark_fill=OURS_MARK, label=label, **look)
            self.add(row, self.time_for(part), gap=14 if label else 8)
            label = ""
        self.skim = False

    def note(self, title: str, notes: list[str]) -> None:
        text = "\n".join([title, *notes])
        row = box(text, face=font("regular", 25), fill=SOFT, ink=GREY, side="centre", leading=36)
        self.add(row, reading_time(" ".join(notes), PASSING) if notes else 0.4, gap=30)

    def verdict(self, run: dict) -> None:
        failed = [r["name"] for r in run.get("results", []) if not r["passed"]]
        count = len(run.get("results", []))
        text = f"Falhou em: {', '.join(failed)}" if failed else f"Passou em {count} de {count} checagens"
        draw = ImageDraw.Draw(self.base)
        draw.text((56, H - 250), "AVALIAÇÃO DA CONVERSA INTEIRA", font=font("bold", 22), fill=MUSTARD, anchor="lm")
        write(draw, (56, H - 230), text, font("bold", 29), "#FF9C8F" if failed else GREEN, PANEL - 112, 40)
        draw.text(
            (56, H - 112), f"{run['scenario']}, {run.get('model', '')}", font=font("regular", 21), fill="#B9A9BE", anchor="lm"
        )
        self.film.show(self.draw(max(0, self.height - (BOTTOM - TOP))), 2.0)


def draw_part(job: tuple) -> tuple[Path, float]:
    """Draws one part of the film: a text card, or a chapter."""
    out, kind, content = job
    with tempfile.TemporaryDirectory() as folder:
        film = Film(Path(folder))
        if kind == "card":
            film.show(text_card(content[0], content[1:]), reading_time(" ".join(content)) + 1)
            return out, film.save(out)
        number, count, chapter, run = content
        steps = list(replay.scenes(chapter, run))
        opening = case_card(number, count, chapter)
        film.show(opening, reading_time(f"{chapter['title']} {chapter['look']}") + 0.4)
        chat = Chat(film, number, count, chapter)
        film.fade(opening, chat.base)
        for scene in steps:
            if scene.kind == "turn":
                chat.turn(scene.turn, scene.skim)
            else:
                chat.note("outro dia" if scene.kind == "day" else replay.cut_text(scene), scene.notes)
        chat.verdict(run)
        return out, film.save(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--story", type=Path, required=True)
    parser.add_argument("--from", dest="folder", type=Path, required=True, help="where the conversations of the story are")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--only", type=int, nargs="*", help="draw only these chapters, without the opening and the closing")
    args = parser.parse_args()
    story = yaml.safe_load(args.story.read_text(encoding="utf-8"))
    chapters = story["chapters"]
    with tempfile.TemporaryDirectory() as folder:
        parts = [("card", [*story["opening"], LEGEND])]
        parts += [("chapter", (n, len(chapters), c, replay.load(args.folder, c))) for n, c in enumerate(chapters, 1)]
        parts += [("card", story["closing"])]
        if args.only:
            parts = [part for n, part in enumerate(parts) if n in args.only and part[0] == "chapter"]
        jobs = [(Path(folder) / f"{n:02d}.mp4", *part) for n, part in enumerate(parts)]
        with ProcessPoolExecutor(WORKERS) as pool:
            done = list(pool.map(draw_part, jobs))
        joined = Path(folder) / "parts.txt"
        joined.write_text("\n".join(f"file '{path}'" for path, _ in done), encoding="utf-8")
        command = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(joined), "-c", "copy"]
        subprocess.run([*command, "-movflags", "faststart", str(args.out)], check=True)
    at = 0.0
    for (_, seconds), part in zip(done, parts, strict=True):
        name = part[1][2]["title"] if part[0] == "chapter" else part[1][0]
        print(f"{int(at) // 60}:{int(at) % 60:02d}  {seconds:5.1f} s  {name}")
        at += seconds
    print(f"{int(at) // 60} min {int(at) % 60} s in {args.out}")


if __name__ == "__main__":
    main()
