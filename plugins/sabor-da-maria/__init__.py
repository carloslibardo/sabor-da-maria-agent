"""Hermes adapter for the menu consultant: tools, hooks and the /cardapio command.

The rules live in the ``sabor`` package, which does not import Hermes. This file only translates between the two.
"""

from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path

from . import schemas
from .sabor import feedback, repeats, verifier, views
from .sabor.consultant import Consultant, SaborError
from .sabor.evidence import Evidence, canonical_url, unknown_amounts
from .sabor.store import StateError, Store

TOOLSET = "sabor"
SHEET = "despensa_dona_maria.xlsx"
WARNING_MARK = "não saiu das minhas contas"
AMOUNT_WARNING = f"\n\n⚠️ Confira antes de usar: {{amounts}} {WARNING_MARK}. Peça para eu recalcular."
_BARE = r"\b(?:[a-z0-9-]+\.)+[a-z]{2,}/(?=\w)"  # receitas.com.br/torta: the model sometimes drops the https://
_LINK = re.compile(rf"(\[[^\]]*\]\()?((?:https?://|\bwww\.|{_BARE})[^\s)\]>\"'*`”…—]+)(?(1)\))", re.IGNORECASE)
UNOPENED = "(link que ainda preciso conferir)"
REFUSALS = "refusals.jsonl"
ARGUMENT_CHARS = 300
RECALCULATE = (
    "Sua resposta anterior citou um valor que não veio de ferramenta. Recalcule com as ferramentas e corrija. "
    "Se era só um exemplo, diga que ele não vale, sem escrever o número de novo."
)
logger = logging.getLogger(__name__)


def _home() -> Path:
    try:
        from hermes_constants import get_hermes_home

        return Path(get_hermes_home())
    except ImportError:
        return Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes")


def _sheet(home: Path) -> Path:
    """The spreadsheet shipped with the profile, unless SABOR_DESPENSA points to another one."""
    configured = os.environ.get("SABOR_DESPENSA")
    if configured:
        return Path(configured).expanduser()
    shipped = home / "data" / SHEET
    return shipped if shipped.exists() else Path(__file__).resolve().parents[2] / "data" / SHEET


def _reader(llm: object) -> verifier.Reader | None:
    """The second reading runs on the model of the conversation, through the host. SABOR_VERIFIER=off leaves the rules alone."""
    if llm is None or os.environ.get("SABOR_VERIFIER", "on").strip().lower() in ("off", "0", "no", "false"):
        return None

    def read(question: verifier.Question) -> verifier.Verdict:
        result = llm.complete_structured(
            instructions=question.instructions,
            input=[{"type": "text", "text": question.text()}],
            json_schema=verifier.SCHEMA,
            schema_name="veredito",
            max_tokens=300,
            timeout=45,
            purpose="sabor.proof-verifier",
        )
        return verifier.verdict(result.parsed)

    return read


class Plugin:
    def __init__(self, home: Path, llm: object = None) -> None:
        self.evidence = Evidence()
        self.store = Store(home / "sabor-da-maria")
        self._last_session = ""
        self.consultant = Consultant(self.store, _sheet(home), self.evidence, _reader(llm))

    def handler(self, name: str):
        method = getattr(self.consultant, name)

        def handle(args: dict, session_id: str | None = None, **_: object) -> str:
            try:
                result = method(session_id, **(args or {}))
                if name == "agent_feedback":
                    _, asked = self.evidence.latest(session_id)
                    self._keep_feedback("conversa", session_id or "", {"ela_disse": args["quote"], "resposta": asked})
            except SaborError as error:
                result = error.payload
                self._keep_refusal(name, session_id, args or {}, result)
            except (StateError, ValueError, KeyError, TypeError, AttributeError) as error:
                result = {"ok": False, "erro": str(error), "como_resolver": "confira os campos da chamada e tente de novo"}
            return json.dumps(result, ensure_ascii=False)

        return handle

    def _keep_refusal(self, tool: str, session_id: str | None, args: dict, payload: dict) -> None:
        """A refusal that was wrong is the next test. It is kept with her words, so that a person can tell which ones were."""
        said, asked = self.evidence.latest(session_id)
        record = {"tool": tool, "session": session_id or "", "erro": payload["erro"], "como_resolver": payload["como_resolver"]}
        try:
            self.store.note(REFUSALS, record | {"args": _brief(args), "ela_disse": said, "pergunta": asked})
        except OSError as error:  # the note is for people; the answer to the model does not depend on it
            logger.warning("sabor-da-maria: a refusal could not be noted: %s", error)

    def _keep_repeats(self, reply: str, session_id: str) -> None:
        """A price asked twice is a mistake that no tool refuses. It is noted for a person, and the reply stays as it is."""
        try:
            for repeat in self.consultant.prices_asked_again(reply):
                said, _ = self.evidence.latest(session_id)
                self.store.note(repeats.LOG, {"session": session_id, **repeat, "ela_disse": said, "resposta": reply})
        except Exception as error:  # a note for a person must never cost her the reply
            logger.warning("sabor-da-maria: a repeated question could not be noted: %s", error)

    def pre_llm_call(
        self, session_id: str = "", user_message: object = "", conversation_history: list | None = None, **_: object
    ) -> dict:
        self.evidence.start_turn(session_id, user_message, conversation_history or [])
        self._last_session = session_id
        notices = [RECALCULATE] if _last_reply_was_flagged(conversation_history or []) else []
        notices += [feedback.NOTICE] if self._complained(session_id) else []
        context = self.consultant.context("\n".join(notices))
        self.evidence.add_amounts(session_id, context)
        return {"context": context}

    def _complained(self, session_id: str) -> bool:
        said, asked = self.evidence.latest(session_id)
        kind = feedback.complaint(said)
        if kind:
            self._keep_feedback("percebido", session_id, {"tipo": kind, "ela_disse": said, "resposta": asked})
        return bool(kind)

    def _keep_feedback(self, origin: str, session_id: str, record: dict) -> None:
        try:
            self.store.note(feedback.LOG, {"origem": origin, "session": session_id, **record})
        except OSError as error:  # the log is for people; her answer does not depend on it
            logger.warning("sabor-da-maria: feedback could not be noted: %s", error)

    def post_tool_call(
        self, tool_name: str = "", args: dict | None = None, result: object = None, session_id: str = "", **_: object
    ) -> None:
        text = result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, default=str)
        self.evidence.add_amounts(session_id, text)
        if tool_name == "web_extract":
            self._keep_pages((args or {}).get("urls") or [], text)

    def _keep_pages(self, requested: list, text: str) -> None:
        """Remember what each page says. A redirect is kept under the address the agent asked for as well."""
        try:
            pages = json.loads(text[text.find("{") : text.rfind("}") + 1]).get("results", [])
        except (ValueError, AttributeError):
            return
        asked = requested if len(requested) == len(pages) else [""] * len(pages)
        for address, page in zip(asked, pages, strict=True):
            content = page.get("content") or ""
            if not content or page.get("error"):
                continue
            for url in {canonical_url(str(address)), canonical_url(page.get("url") or "")} - {None}:
                self.store.save_page(url, page.get("title") or "", content)

    def transform_llm_output(self, response_text: str = "", session_id: str = "", **_: object) -> str | None:
        self._keep_repeats(response_text, session_id)
        checked = self._checked(response_text, session_id)
        self.evidence.replied(session_id, checked)
        return checked if checked != response_text else None

    def _checked(self, reply: str, session_id: str) -> str:
        checked = self._without_unopened_links(reply, session_id)
        unknown = unknown_amounts(checked, self.evidence.amounts(session_id))
        if not unknown:
            return checked
        shown = [views.brl(v) for v in unknown]
        logger.warning("sabor-da-maria: amounts without a source in a reply: %s", shown)
        return checked + AMOUNT_WARNING.format(amounts=", ".join(shown))

    def _without_unopened_links(self, reply: str, session_id: str) -> str:
        """An address reaches her only when the page was opened, or when she sent it herself."""
        hers = {_page_of(m[2].rstrip(".,;:!?")) for m in _LINK.finditer(self.evidence.everything(session_id))}

        def check(match: re.Match) -> str:
            address = match[2].rstrip(".,;:!?")
            url = _page_of(address)
            if url and (url in hers or self.store.page(url)):
                return match[0]
            logger.warning("sabor-da-maria: a link that was never opened was removed from a reply")
            return UNOPENED if match[1] else UNOPENED + match[2][len(address) :]

        return _LINK.sub(check, reply)

    def cardapio(self, raw_args: str = "") -> str:
        return views.summary_text(self.consultant.menu_summary())

    def feedback(self, raw_args: str = "", session_id: str = "") -> str:
        """/feedback: whoever uses the agent says what was good or bad. The words are kept as they are, and no model reads them first."""
        text = raw_args.strip()
        ids = feedback.removal(text)
        if not text or ids == []:
            saved = "\n".join(feedback.shown(self.store.read())) or "Nenhum guardado ainda."
            return f"Escreva /feedback e o que achou. Para tirar um: /feedback apagar f1.\n{saved}"
        if ids:
            try:
                with self.store.change("feedback", {"remove": ids}) as state:
                    feedback.remove(state, ids)
            except SaborError as error:
                return f"{error}. {error.payload['como_resolver']}".capitalize()
            return "Apagado."
        session = session_id or self._last_session
        said, _ = self.evidence.latest(session)
        self._keep_feedback(
            "comando", session, {"ela_disse": text, "ultima_mensagem": said, "resposta": self.evidence.last_reply(session)}
        )
        with self.store.change("feedback", {"text": text}) as state:
            feedback.keep(state, text, comment=True)
        return "Anotei, obrigada. Já vale para a próxima mensagem."


def _brief(value: object) -> object:
    """The arguments of a call without the long texts, such as the steps of a recipe."""
    if isinstance(value, dict):
        return {key: _brief(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_brief(item) for item in value]
    return value[:ARGUMENT_CHARS] + "…" if isinstance(value, str) and len(value) > ARGUMENT_CHARS else value


def _page_of(address: str) -> str | None:
    return canonical_url(address if "://" in address else f"https://{address}")


def _last_reply_was_flagged(history: list[dict]) -> bool:
    last = next((m for m in reversed(history) if m.get("role") == "assistant" and m.get("content")), {})
    return WARNING_MARK in str(last.get("content"))


def register(ctx) -> None:
    plugin = Plugin(_home(), getattr(ctx, "llm", None))
    for spec in schemas.TOOLS:
        ctx.register_tool(
            name=spec["name"],
            toolset=TOOLSET,
            schema=spec,
            handler=plugin.handler(spec["name"]),
            description=spec["description"],
            emoji="🍲",
        )
    ctx.register_hook("pre_llm_call", plugin.pre_llm_call)
    ctx.register_hook("post_tool_call", plugin.post_tool_call)
    ctx.register_hook("transform_llm_output", plugin.transform_llm_output, hold_stream=True)  # she sees only the checked reply
    ctx.register_command(
        "cardapio", plugin.cardapio, description="Resumo do cardápio, das compras e dos preços, sem chamar o modelo"
    )
    ctx.register_command("feedback", plugin.feedback, description="Diga o que achou do atendimento: /feedback e o seu texto")
