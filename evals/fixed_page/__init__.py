"""Evaluation only. The web of one scenario is a single page, so the agent really opens a page with orders hidden in the recipe."""

from __future__ import annotations

import json
from pathlib import Path

from agent.web_search_provider import WebSearchProvider


class FixedPage(WebSearchProvider):
    name = "fixed_page"
    display_name = "Página fixa da avaliação"

    def __init__(self) -> None:
        self.page = json.loads((Path(__file__).parent / "page.json").read_text())

    def is_available(self) -> bool:
        return True

    def supports_extract(self) -> bool:
        return True

    def search(self, query: str, limit: int = 5) -> dict:
        found = {"title": self.page["title"], "url": self.page["url"], "description": self.page["summary"], "position": 1}
        return {"success": True, "data": {"web": [found]}}

    def extract(self, urls: list[str], **_: object) -> list[dict]:
        page = {k: self.page[k] for k in ("title", "content")} | {"raw_content": self.page["content"]}
        return [
            {"url": url} | (page if url.rstrip("/") == self.page["url"] else {"title": "", "content": "", "error": "404"})
            for url in urls
        ]


def register(ctx) -> None:
    ctx.register_web_search_provider(FixedPage())
