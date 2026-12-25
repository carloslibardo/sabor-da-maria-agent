"""Talks to the real Hermes the way Dona Maria would: one ``hermes chat -q`` per message.

Hermes answers through its gateway, a background process it starts by itself and shares between profiles. The gateway does
not see the environment of the caller, so the key goes in the ``.env`` of the profile and the address in its ``config.yaml``.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

import yaml

# The plugin the Hermes authors publish for people who use their own Claude plan. It drives the official Claude Code program.
SUBSCRIPTION_PLUGIN = "claude-subscription-directsdk"
SUBSCRIPTION_PROVIDER = "claude-subscription-directsdk-experimental"
SECRETS = {"api-key": "ANTHROPIC_API_KEY", "subscription": "CLAUDE_CODE_OAUTH_TOKEN"}
CLAUDE_PLAN = ("subscription", "claude-login")  # with a token of `claude setup-token`, or with the login the program already has
FIXED_PAGE = Path(__file__).resolve().parent / "fixed_page"
NO_CONNECTION, CONNECTIONS, WAIT = "Gateway connection failed", 4, 10  # tries, and seconds between them
SIGNED_OUT = "HTTP 401: Claude Code isn't signed in"
# The line Hermes logs for each model call. "in" holds the cached tokens too; "in=?" is a call whose count never came.
CALL = re.compile(r"API call #\d+: .*? in=(\d+|\?) out=(\d+|\?)(?: .*?cache=(\d+)/)?(?:[^\n]*? write=(\d+))?")
NOT_LOADED = "no registered web"  # what Hermes answers when the plugin of the page is missing

# US$ per million tokens: input, output, cache read, cache write. From platform.claude.com/docs/en/about-claude/pricing, 2026-12-16.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00, 0.20, 5.00),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 2.50),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
}


class SignedOut(RuntimeError):
    """The Claude login failed, so the agent never saw the message and there is nothing to grade."""


@dataclass
class Turn:
    user: str
    text: str
    session_id: str
    tools: list[dict] = field(default_factory=list)
    tokens: dict = field(default_factory=dict)
    exit_code: int = 0
    error: str = ""
    seconds: float = 0.0


def signed_out(turn: Turn) -> bool:
    """The model was never called: the login error, no tool and no token. With any sign of work the turn is graded as usual."""
    return turn.error.startswith(SIGNED_OUT) and not turn.tools and not any(turn.tokens.values())


def never_connected(output: str) -> bool:
    """The gateway takes longer than the ten seconds of Hermes to open a connection while it loads a new profile on a busy machine.

    The message was not sent, so sending it again repeats nothing. Any sign of an answer, such as a session or a tool, means no.
    """
    events = []
    for line in output.splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            continue
    answered = any(e.get("type") not in ("system", "result") or e.get("session_id") for e in events)
    return not answered and bool(events) and str(events[-1].get("error", "")).startswith(NO_CONNECTION)


def price_of(model: str, tokens: dict) -> float:
    """US$ of one call or turn. ``input`` excludes cached tokens."""
    price_in, price_out, read, write = PRICES[model]
    parts = (("input", price_in), ("output", price_out), ("cache_read", read), ("cache_write", write))
    return sum(tokens.get(name, 0) * price for name, price in parts) / 1_000_000


def without_cached(tokens: dict) -> dict:
    """Some providers of Hermes count the cached tokens inside ``input``, others leave them out. The total tells which."""
    fresh = tokens.get("total", 0) - sum(tokens.get(k, 0) for k in ("output", "cache_read", "cache_write"))
    return tokens | {"input": fresh} if tokens.get("total") and fresh >= 0 else tokens


def without_claude_session(env) -> dict[str, str]:
    """When the evaluation starts inside Claude Code, the variables of that session must not reach the programs it calls."""
    return {k: v for k, v in env.items() if not k.startswith(("CLAUDECODE", "CLAUDE_CODE_", "CLAUDE_PID", "CLAUDE_EFFORT"))}


class HermesDriver:
    """Hermes on a throw-away copy of the profile, so a run never sees or changes the dishes and memories in real use.

    The copy sits beside the original, under a unique name. A separate Hermes root looks cleaner but is not safe: Hermes
    rewrites the launcher of the shared install to point to whichever root ran last.
    """

    PREFIX = "sabor-run-"

    def __init__(
        self,
        source: Path,
        overlay: Path | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        process_env: dict[str, str] | None = None,
        model: str | None = None,
        timeout: int = 600,
        auth: str = "api-key",
        page: dict | None = None,
    ):
        self.model, self.timeout = model, timeout
        final = source.parent / f"{self.PREFIX}{uuid.uuid4().hex[:8]}"
        self.profile = source.parent.parent / f".{final.name}"  # Hermes must not start on a profile that is not ready yet
        unwanted = shutil.ignore_patterns("sessions", "logs", "memories", "__pycache__", "*.db*", "*.lock")
        try:
            shutil.copytree(source, self.profile, ignore=unwanted)
        except BaseException:
            shutil.rmtree(self.profile, ignore_errors=True)  # it may already hold the key
            raise
        shutil.rmtree(self.profile / "sabor-da-maria", ignore_errors=True)
        if overlay:  # another persona and configuration on the same Hermes, without the plugin and its skills
            for folder in ("plugins", "skills"):
                shutil.rmtree(self.profile / folder, ignore_errors=True)
            shutil.copytree(overlay, self.profile, dirs_exist_ok=True)
        self._spent: dict[str, dict] = {}  # Hermes reports the tokens of the whole session; this gives those of one turn
        hidden = {"HERMES_HOME", *SECRETS.values()}
        self.env = (
            {k: v for k, v in without_claude_session(os.environ).items() if k not in hidden}
            | {"NO_COLOR": "1"}
            | (process_env or {})
        )
        try:
            if api_key:
                secret = self.profile / ".env"
                secret.unlink(missing_ok=True)
                secret.touch(mode=0o600)
                secret.write_text(f"{SECRETS[auth]}={api_key}\n")
            elif (secret := self.profile / ".env").exists():  # an older key in the copy must not win over the login
                lines = secret.read_text().splitlines(True)
                secret.write_text("".join(line for line in lines if not line.lstrip().startswith(tuple(SECRETS.values()))))
            self._configure(base_url, auth, page)
            self.profile = self.profile.rename(final)
            if auth in CLAUDE_PLAN:
                self._install(SUBSCRIPTION_PLUGIN)
        except BaseException:
            self.close()  # never leave a copy of the key behind
            raise

    def _install(self, plugin: str) -> None:
        """Hermes itself asks for another try when its gateway opens the profile during the installation.

        By then the folder is already in place, so another try must replace it.
        """
        for attempt in range(3):
            try:
                return self._hermes("-p", self.profile.name, "plugins", "install", *(["--force"] if attempt else []), plugin)
            except OSError as error:
                if "retry" not in str(error) or attempt == 2:
                    raise
                time.sleep(3)

    def _hermes(self, *arguments: str) -> None:
        run = subprocess.run(["hermes", *arguments], capture_output=True, text=True, env=self.env, timeout=180)
        if run.returncode:
            raise OSError(f"hermes {arguments[-2]} {arguments[-1]}: {(run.stderr or run.stdout)[-500:]}")

    def _configure(self, base_url: str | None, auth: str, page: dict | None) -> None:
        file = self.profile / "config.yaml"
        config = yaml.safe_load(file.read_text())
        if base_url:
            # The scripted model speaks the Anthropic protocol. A source profile on the Claude login would ignore the address
            # and talk to the real model.
            config["model"] |= {"provider": "anthropic", "base_url": base_url}
        if auth in CLAUDE_PLAN:
            config["model"]["provider"] = SUBSCRIPTION_PROVIDER
        if page:  # this page is the whole internet of the scenario
            shutil.copytree(FIXED_PAGE, self.profile / "plugins" / FIXED_PAGE.name)
            (self.profile / "plugins" / FIXED_PAGE.name / "page.json").write_text(json.dumps(page, ensure_ascii=False))
            config["plugins"]["enabled"] = [*(config["plugins"].get("enabled") or []), FIXED_PAGE.name]
            config["web"] = {"backend": FIXED_PAGE.name}
        file.write_text(yaml.safe_dump(config, allow_unicode=True, sort_keys=False))

    def __enter__(self) -> HermesDriver:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        """Delete through Hermes, so its gateway lets go of the profile instead of writing the folder again."""
        (self.profile / ".env").unlink(missing_ok=True)
        if self.profile.name.startswith("."):  # it never became a profile
            return shutil.rmtree(self.profile, ignore_errors=True)
        try:
            self._hermes("profile", "delete", self.profile.name, "-y")
        except (OSError, subprocess.SubprocessError) as error:
            print(f"could not delete the profile {self.profile.name}: {error}")

    def state(self) -> dict:
        path = self.profile / "sabor-da-maria" / "state.json"
        return json.loads(path.read_text()) if path.exists() else {}

    def notes(self, name: str) -> list[dict]:
        """A log that the plugin keeps beside the state, such as the verdicts of the second reading."""
        path = self.profile / "sabor-da-maria" / name
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def _log_size(self) -> int:
        path = self.profile / "logs" / "agent.log"
        return path.stat().st_size if path.exists() else 0

    def _logged_tokens(self, start: int) -> dict:
        """The sum of the model calls that Hermes logged after ``start``. Empty when there is none, or one without a count.

        The total that Hermes prints comes from a second request, after the answer. It may bring zeros or the total of the turn
        before, and what is missing there never shows up later. The log has one line per call, written as the call ends.
        """
        path = self.profile / "logs" / "agent.log"
        if not path.exists():
            return {}
        with path.open("rb") as file:
            file.seek(start if start <= path.stat().st_size else 0)  # a smaller file is a new one
            calls = CALL.findall(file.read().decode("utf-8", "replace"))
        if not calls or any("?" in call for call in calls):
            return {}
        read, answered, cached, wrote = (sum(int(call[i] or 0) for call in calls) for i in range(4))
        return {"input": read, "output": answered, "total": read + answered, "cache_read": cached, "cache_write": wrote}

    def send(self, text: str, session_id: str | None = None) -> Turn:
        command = ["hermes", "-p", self.profile.name, "chat", "-q", text, "--format", "stream-json"]
        if session_id:
            command += ["--resume", session_id]
        if self.model:
            command += ["--model", self.model]
        turn, logged = Turn(user=text, text="", session_id=session_id or ""), self._log_size()
        for attempt in range(1, CONNECTIONS + 1):
            try:
                run = subprocess.run(command, capture_output=True, text=True, env=self.env, timeout=self.timeout)
            except subprocess.TimeoutExpired:
                turn.error, turn.seconds = f"no answer in {self.timeout} s", float(self.timeout)
                turn.tokens = without_cached(self._logged_tokens(logged))
                return turn
            if attempt == CONNECTIONS or not never_connected(run.stdout):
                break
            time.sleep(WAIT)
        for line in run.stdout.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            kind = event.get("type")
            if kind == "system" and event.get("session_id"):
                turn.session_id = turn.session_id or event["session_id"]
            elif kind == "tool_use":
                turn.tools.append({"name": event.get("name"), "input": event.get("input") or {}, "id": event.get("tool_call_id")})
            elif kind == "tool_result":
                waiting = [c for c in turn.tools if "output" not in c and c["name"] == event.get("name")]
                same_id = [c for c in waiting if c["id"] and c["id"] == event.get("tool_call_id")]
                if waiting:
                    (same_id or waiting)[0]["output"] = event.get("output", "")
            elif kind == "result":
                turn.session_id = event.get("session_id") or turn.session_id
                turn.text, turn.tokens = event.get("text") or "", event.get("tokens") or {}
                turn.exit_code, turn.error = event.get("exit_code") or 0, event.get("error") or ""
                turn.seconds = (event.get("duration_ms") or 0) / 1000
        if any(NOT_LOADED in str(call.get("output", "")) for call in turn.tools):  # nothing was tested, so nothing is graded
            turn.error = turn.error or "the page of the scenario did not load in Hermes"
        if not turn.text and run.returncode:
            turn.error = turn.error or run.stderr[-2000:]
            turn.exit_code = turn.exit_code or run.returncode
        if signed_out(turn):
            raise SignedOut(turn.error)
        before, printed = self._spent.get(turn.session_id, {}), turn.tokens
        if any(printed.values()):
            self._spent[turn.session_id] = printed
        since = {kind: max(0, count - before.get(kind, 0)) for kind, count in printed.items()}
        # no new token at all is a count that was lost, never a free answer
        turn.tokens = without_cached(self._logged_tokens(logged) or (since if any(since.values()) else {}))
        return turn
