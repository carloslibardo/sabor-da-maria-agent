"""Small structured calls to Claude for the simulated customer and the judge, with the money they cost.

There are two ways of paying. ``api-key`` uses the Anthropic SDK. ``subscription`` and ``claude-login`` are for a person who runs the evaluation on their own
Claude plan: it asks the official Claude Code program, the only client a plan may be used with, and never touches the token itself.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from typing import TypeVar

import anthropic
from pydantic import BaseModel, ValidationError

from .driver import price_of, without_claude_session

T = TypeVar("T", bound=BaseModel)


class Refused(RuntimeError):
    """The model declined, was cut off or could not be reached. The trial counts as not graded, never as a pass."""


class ApiCaller:
    def __init__(self, api_key: str, model: str, effort: str = "low", max_tokens: int = 8000):
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model, self.effort, self.max_tokens = model, effort, max_tokens
        self.spent = 0.0

    def ask(self, system: str, messages: list[dict], shape: type[T]) -> T:
        try:
            response = self.client.messages.parse(
                model=self.model,
                max_tokens=self.max_tokens,
                system=system,
                messages=messages,
                output_config={"effort": self.effort},
                output_format=shape,
            )
        except (anthropic.AnthropicError, ValidationError) as error:
            raise Refused(f"{self.model}: {type(error).__name__}") from error
        usage = response.usage
        self.spent += price_of(
            self.model,
            {
                "input": usage.input_tokens,
                "output": usage.output_tokens,
                "cache_read": usage.cache_read_input_tokens or 0,
                "cache_write": usage.cache_creation_input_tokens or 0,
            },
        )
        if response.stop_reason != "end_turn" or response.parsed_output is None:
            raise Refused(f"{self.model} stopped with {response.stop_reason}")
        return response.parsed_output


class SubscriptionCaller:
    """One ``claude -p`` per question, without tools, settings or saved session. ``spent`` is what the same call costs on the API."""

    def __init__(self, token: str, model: str, effort: str = "low", timeout: int = 300):
        self.model, self.effort, self.timeout = model, effort, timeout
        self.env = {k: v for k, v in without_claude_session(os.environ).items() if not k.startswith("ANTHROPIC_")}
        if token:  # without one, the program uses the login it already has
            self.env["CLAUDE_CODE_OAUTH_TOKEN"] = token
        self.spent = 0.0

    def ask(self, system: str, messages: list[dict], shape: type[T]) -> T:
        command = ["claude", "-p", "--model", self.model, "--effort", self.effort, "--system-prompt", system]
        command += ["--output-format", "json", "--json-schema", json.dumps(shape.model_json_schema())]
        command += ["--tools", "", "--safe-mode", "--no-session-persistence"]
        try:
            with tempfile.TemporaryDirectory() as empty:
                run = subprocess.run(
                    command,
                    input=_as_text(messages),
                    capture_output=True,
                    text=True,
                    env=self.env,
                    cwd=empty,
                    timeout=self.timeout,
                )
            answer = json.loads(run.stdout)
            self.spent += answer.get("total_cost_usd") or 0.0
            if answer.get("is_error"):
                raise Refused(f"{self.model}: {str(answer.get('result'))[:200]}")
            return shape.model_validate(answer["structured_output"])
        except (OSError, subprocess.SubprocessError, ValueError, KeyError) as error:
            raise Refused(f"{self.model}: {type(error).__name__}") from error


def _as_text(messages: list[dict]) -> str:
    """The program takes one message, so a conversation goes as a transcript."""
    if len(messages) == 1:
        return messages[0]["content"]
    names = {"user": "Você recebeu", "assistant": "Você escreveu"}
    lines = [f"[{names[m['role']]}]\n{m['content']}" for m in messages]
    return "\n\n".join([*lines, "Responda agora à última mensagem que você recebeu."])


Caller = ApiCaller | SubscriptionCaller


def caller(auth: str, secret: str, model: str, effort: str = "low") -> Caller:
    return (ApiCaller if auth == "api-key" else SubscriptionCaller)(secret, model, effort)
