"""Evidence of the conversation: what she really said, and which amounts have a known origin."""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from decimal import Decimal
from urllib.parse import parse_qsl, urlencode, urlsplit

from .text import contains, money_in, norm

STATE_TAG = "estado_sabor_da_maria"
SHORT_QUOTE = 8
_BLOCKS = re.compile(r"<([a-z][a-z0-9_-]*)>.*?</\1>", re.DOTALL | re.IGNORECASE)
_ALWAYS_KNOWN = {Decimal("0.00"), Decimal("80.00")}


@dataclass
class Conversation:
    messages: list[str] = field(default_factory=list)
    amounts: set[Decimal] = field(default_factory=set)


class Evidence:
    def __init__(self) -> None:
        self._conversations: dict[str, Conversation] = {}
        self._current: str | None = None
        self._lock = threading.RLock()

    def start_turn(self, session_id: str, user_message: object, history: list[dict]) -> None:
        """Rebuild the conversation from the history that Hermes hands over at each turn."""
        talk = Conversation()
        for message in history:
            text = _plain(message.get("content"))
            if message.get("role") == "user":
                talk.messages.append(_BLOCKS.sub(" ", text))
            if message.get("role") in ("user", "tool"):
                talk.amounts |= money_in(text)
        latest = _plain(user_message)
        talk.amounts |= money_in(latest)
        latest = _BLOCKS.sub(" ", latest)
        if not talk.messages or norm(talk.messages[-1]) != norm(latest):
            talk.messages.append(latest)
        with self._lock:
            self._conversations[session_id] = talk
            self._current = session_id

    def add_amounts(self, session_id: str | None, text: str) -> None:
        talk = self._talk(session_id)
        if talk:
            with self._lock:
                talk.amounts |= money_in(text)

    def amounts(self, session_id: str | None) -> set[Decimal]:
        talk = self._talk(session_id)
        return _ALWAYS_KNOWN | (talk.amounts if talk else set())

    def said(self, session_id: str | None, quote: str, latest: bool = False) -> bool:
        """True when she wrote these words. Short answers such as "sim" count only in her latest message."""
        talk = self._talk(session_id)
        if not talk or not talk.messages:
            return False
        only_latest = latest or len(norm(quote)) < SHORT_QUOTE
        return any(contains(message, quote) for message in (talk.messages[-1:] if only_latest else talk.messages))

    def _talk(self, session_id: str | None) -> Conversation | None:
        with self._lock:
            return self._conversations.get(session_id or "") or self._conversations.get(self._current or "")


def _plain(content: object) -> str:
    if isinstance(content, list):
        return "\n".join(str(part.get("text", "")) for part in content if isinstance(part, dict))
    return content if isinstance(content, str) else ""


def unknown_amounts(reply: str, known: set[Decimal]) -> list[Decimal]:
    return sorted(money_in(reply) - known)


def canonical_url(url: str) -> str | None:
    """Same page, same key: ignores scheme, case of the host, tracking parameters, fragment and final slash."""
    parts = urlsplit((url or "").strip())
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        return None
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query) if not k.lower().startswith(("utm_", "fbclid", "gclid"))])
    port = f":{parts.port}" if parts.port else ""
    return f"https://{parts.hostname}{port}{parts.path.rstrip('/')}{'?' + query if query else ''}"
