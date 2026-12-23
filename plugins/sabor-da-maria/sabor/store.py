"""State on disk: one JSON file replaced atomically, an audit log, the refusals, and the pages the agent opened."""

from __future__ import annotations

import json
import os
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

PAGE_LIMIT = 40
PAGE_CHARS = 60_000
NOTES_BYTES = 1_000_000


class StateError(Exception):
    """The saved state cannot be read."""


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Store:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self._lock = threading.RLock()

    def read(self) -> dict:
        with self._lock:
            empty = {"version": 1, "kitchen": {}, "dishes": {}, "offers": {}, "pantry_updates": {}, "sequence": 0}
            empty["kitchen_costs"] = {}
            return {**empty, **self._load("state.json")}

    @contextmanager
    def change(self, event: str, data: object) -> Iterator[dict]:
        """Yield the state for editing. It is saved and logged only if the block finishes."""
        with self._lock:
            state = self.read()
            yield state
            self._save("state.json", state)
            with (self.root / "events.jsonl").open("a", encoding="utf-8") as log:
                log.write(json.dumps({"at": now(), "event": event, "data": data}, ensure_ascii=False) + "\n")

    def note(self, name: str, record: dict) -> None:
        """Append one line to a log beside the state. It changes nothing in the state, and a full log loses its oldest half."""
        with self._lock:
            self.root.mkdir(parents=True, exist_ok=True)
            path = self.root / name
            if path.exists() and path.stat().st_size > NOTES_BYTES:
                lines = path.read_text(encoding="utf-8").splitlines(True)
                path.write_text("".join(lines[len(lines) // 2 :]), encoding="utf-8")
            with path.open("a", encoding="utf-8") as log:
                log.write(json.dumps({"at": now(), **record}, ensure_ascii=False) + "\n")

    def page(self, url: str) -> dict | None:
        with self._lock:
            return self._load("pages.json").get(url)

    def save_page(self, url: str, title: str, text: str) -> None:
        with self._lock:
            pages = self._load("pages.json")
            pages.pop(url, None)
            pages[url] = {"title": title, "text": text[:PAGE_CHARS], "at": now()}
            self._save("pages.json", dict(list(pages.items())[-PAGE_LIMIT:]))

    def _load(self, name: str) -> dict:
        path = self.root / name
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise StateError(f"o arquivo {path} está danificado; guarde uma cópia e apague o original para recomeçar") from exc

    def _save(self, name: str, data: dict) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        temporary = self.root / f".{name}.tmp"
        with temporary.open("w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=1)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, self.root / name)
