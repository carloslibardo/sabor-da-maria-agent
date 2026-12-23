"""Evidence of the conversation: what she really said, and which amounts have a known origin."""

from __future__ import annotations

import re
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from itertools import pairwise
from urllib.parse import parse_qsl, urlencode, urlsplit

from . import feedback
from .proof import Heard, join_numbers, prices
from .text import CENT, contains, loose_amounts, money_in, norm, spoken

STATE_TAG = "estado_sabor_da_maria"
SHORT_QUOTE = 8
_BLOCKS = re.compile(r"<([a-z][a-z0-9_-]*)>.*?</\1>", re.DOTALL | re.IGNORECASE)
# "R$ 3,49 ÷ 0,90": what is left after the app's 10%, a factor of the written math and not money.
_APP_SHARE = re.compile(r"(?:[÷×*/·]|\bx)\s*0,90(?![\d,]|\s*(?:reais|real)\b)")
_ALWAYS_KNOWN = {Decimal("0.00"), Decimal("80.00")}
# When a conversation gets long, Hermes replaces the old turns with a summary that a model wrote, and may deliver it as a user
# message, alone or joined to one of hers (agent/context_compressor.py). A summary is never her words.
SUMMARY_FLAG = "_compressed_summary"
_SUMMARY_END = "--- END OF CONTEXT SUMMARY"
_SUMMARY_MARKS = ("[CONTEXT COMPACTION", "[CONTEXT SUMMARY]", "[PRIOR CONTEXT", "[END OF PRIOR CONTEXT", _SUMMARY_END)


@dataclass
class Conversation:
    messages: list[str] = field(default_factory=list)
    asked: list[str] = field(default_factory=list)  # what the agent wrote just before each message
    amounts: set[Decimal] = field(default_factory=set)
    reply: str = ""  # what the agent wrote after her latest message


class Evidence:
    def __init__(self) -> None:
        self._conversations: dict[str, Conversation] = {}
        self._lock = threading.RLock()

    def start_turn(self, session_id: str, user_message: object, history: list[dict]) -> None:
        """Rebuild the conversation from the history that Hermes hands over at each turn."""
        talk, reply = Conversation(), ""
        for message in history:
            text = _plain(message.get("content"))
            summary = _has_summary(message, text)
            if message.get("role") == "assistant":
                reply = "" if summary else text or reply  # a summary is not a question that she answered
            if message.get("role") == "user":
                typed = _after_summary(text) if summary else text
                if typed.strip() or not summary:
                    talk.messages.append(_hers(typed))
                    talk.asked.append(reply)
                    talk.amounts |= _amounts_she_said(typed)
                reply = ""
            if message.get("role") in ("user", "tool"):
                talk.amounts |= money_in(feedback.without(text))
        latest = _plain(user_message)
        talk.amounts |= money_in(latest) | _amounts_she_said(latest)
        latest = _hers(latest)
        if reply or not talk.messages or norm(talk.messages[-1]) != norm(latest):
            talk.messages.append(latest)
            talk.asked.append(reply)
        with self._lock:
            self._conversations[session_id] = talk

    def add_amounts(self, session_id: str | None, text: str) -> None:
        talk = self._talk(session_id)
        if talk:
            with self._lock:
                talk.amounts |= money_in(feedback.without(text))

    def replied(self, session_id: str | None, text: str) -> None:
        if talk := self._talk(session_id):
            talk.reply = text

    def last_reply(self, session_id: str | None) -> str:
        """The newest reply, also before she writes again. A command of hers arrives at that moment."""
        talk = self._talk(session_id)
        return (talk.reply or talk.asked[-1]) if talk and talk.messages else ""

    def amounts(self, session_id: str | None) -> set[Decimal]:
        talk = self._talk(session_id)
        return _ALWAYS_KNOWN | (talk.amounts if talk else set())

    def said(self, session_id: str | None, quote: str, latest: bool = False) -> bool:
        return self.find(session_id, quote, latest) is not None

    def find(
        self, session_id: str | None, quote: str, latest: bool = False, skip: Callable[[Heard], bool] | None = None
    ) -> Heard | None:
        """Her newest message with these words. Short answers such as "sim" count only in her latest message."""
        talk, quote = self._talk(session_id), spoken(quote or "")
        if not talk or not talk.messages:
            return None
        newest = len(talk.messages) - 1
        oldest = newest if latest or len(norm(quote)) < SHORT_QUOTE else 0
        for index in range(newest, oldest - 1, -1):
            if contains(talk.messages[index], quote):
                later = tuple(talk.messages[index + 1 :])
                heard = Heard(session_id or "", index, quote, talk.messages[index], talk.asked[index], later)
                if not (skip and skip(heard)):
                    return heard
        return None

    def find_all(self, session_id: str | None, quote: str) -> list[Heard]:
        """Every message of hers with these words, the newest first. A short one counts in an older message only when it is all of it."""
        talk, quote = self._talk(session_id), spoken(quote or "")
        if not talk or not norm(quote):
            return []
        short = len(norm(quote)) < SHORT_QUOTE
        return [
            Heard(session_id or "", i, quote, said, talk.asked[i], tuple(talk.messages[i + 1 :]))
            for i, said in reversed(list(enumerate(talk.messages)))
            if (norm(said) == norm(quote) if short and i < len(talk.messages) - 1 else contains(said, quote))
        ]

    def latest(self, session_id: str | None) -> tuple[str, str]:
        """Her latest message and what the agent had written just before it."""
        talk = self._talk(session_id)
        return (talk.messages[-1], talk.asked[-1]) if talk and talk.messages else ("", "")

    def answer(self, session_id: str | None) -> tuple[str, str, int]:
        """Everything she wrote since the last message of the agent, that message, and the position of her answer."""
        talk = self._talk(session_id)
        if not talk or not talk.messages:
            return "", "", -1
        newest = len(talk.messages) - 1
        first = next((i for i in range(newest, -1, -1) if talk.asked[i].strip()), 0)
        return " ; ".join(talk.messages[first:]), talk.asked[first], first

    def position(self, session_id: str | None, quote: str) -> int:
        """Index of her newest message with these words, however short. -1 when they are from another conversation."""
        talk = self._talk(session_id)
        places = [i for i, m in enumerate(talk.messages) if contains(m, spoken(quote))] if talk else []
        return places[-1] if places else -1

    def already_said(self, heard: Heard, mark: dict | None) -> bool:
        """True when ``heard`` is not newer than the message in ``mark``. A shortened history makes the mark useless, not a trap."""
        talk = self._talk(heard.session)
        if not talk or not mark or mark["session"] != heard.session or mark["index"] >= len(talk.messages):
            return False
        return talk.messages[mark["index"]] == mark["message"] and heard.index <= mark["index"]

    def newest(self, session_id: str | None, included: bool = False) -> dict:
        """A mark of her newest message, to tell later what she said after it, or from it on when ``included``."""
        talk = self.exchanges(session_id)
        talk = talk[:-1] if included else talk
        return {"session": session_id, "messages": len(talk), "newest": list(talk[-1]) if talk else []}

    def since(self, session_id: str | None, mark: dict | None) -> int | None:
        """Index of the first message after ``mark``. None for another conversation, or a shortened one: there nobody knows what came first."""
        talk = self.exchanges(session_id)
        if not mark or mark["session"] != session_id or mark["messages"] > len(talk):
            return None
        at = mark["messages"]
        # Hermes and this plugin add blocks to a message, and what is left of it may have other spaces.
        return at if not at or [norm(t) for t in talk[at - 1]] == [norm(t) for t in mark["newest"]] else None

    def everything(self, session_id: str | None) -> str:
        talk = self._talk(session_id)
        return "\n".join(talk.messages) if talk else ""

    def exchanges(self, session_id: str | None) -> list[tuple[str, str]]:
        """What the agent wrote before each message of hers, and the message."""
        talk = self._talk(session_id)
        return list(zip(talk.asked, talk.messages, strict=True)) if talk else []

    def _talk(self, session_id: str | None) -> Conversation | None:
        """A conversation without an id is nobody's: her words are never looked up there."""
        if not session_id:
            return None
        with self._lock:
            return self._conversations.get(session_id)


def _hers(text: str) -> str:
    """Only what she typed: blocks added by Hermes or by this plugin are not her words."""
    return spoken(_BLOCKS.sub(" ", text))


def _has_summary(message: dict, text: str) -> bool:
    return bool(message.get(SUMMARY_FLAG)) or any(mark in text for mark in _SUMMARY_MARKS)


def _after_summary(text: str) -> str:
    """What she typed in a message that carries a summary: only what comes after the end marker. In doubt, nothing."""
    _, found, rest = text.rpartition(_SUMMARY_END)
    return rest.partition("\n")[2].strip() if found else ""


def _plain(content: object) -> str:
    if isinstance(content, list):
        return "\n".join(str(part.get("text", "")) for part in content if isinstance(part, dict))
    return content if isinstance(content, str) else ""


def _amounts_she_said(text: str) -> set[Decimal]:
    """On the phone she writes "vendo por 25": any number of hers may be an amount."""
    return {number.quantize(CENT) for number in prices(_hers(text))}


def unknown_amounts(reply: str, known: set[Decimal]) -> list[Decimal]:
    reply = _APP_SHARE.sub(" ", reply)
    return sorted((money_in(reply) | loose_amounts(reply) | _amounts_in_words(reply)) - known)


def _amounts_in_words(reply: str) -> set[Decimal]:
    """ "Vinte e cinco reais e dez centavos". Digits are left to ``money_in``."""
    words = join_numbers(re.sub(r"\d+", "digits", norm(reply)).split())
    found = set()
    for at, (value, unit) in enumerate(pairwise(words)):
        if isinstance(value, int) and unit == "reais":
            tail = words[at + 2 : at + 5]
            cents = tail[1] if tail[::2] == ["e", "centavos"] and isinstance(tail[1], int) else 0
            found.add((value + Decimal(cents) / 100).quantize(CENT))
    return found


def canonical_url(url: str) -> str | None:
    """Same page, same key: ignores scheme, case of the host, tracking parameters, fragment and final slash."""
    try:
        parts = urlsplit((url or "").strip())
        port = f":{parts.port}" if parts.port else ""
    except ValueError:  # "http://x:80a/" is not an address
        return None
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        return None
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query) if not k.lower().startswith(("utm_", "fbclid", "gclid"))])
    return f"https://{parts.hostname}{port}{parts.path.rstrip('/')}{'?' + query if query else ''}"
