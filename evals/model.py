"""Small structured calls to the Claude API for the simulated customer and the judge, with the money they cost."""

from __future__ import annotations

from typing import TypeVar

import anthropic
from pydantic import BaseModel

from .driver import price_of

T = TypeVar("T", bound=BaseModel)


class Refused(RuntimeError):
    """The model declined or was cut off. The trial counts as not graded, never as a pass."""


class Caller:
    def __init__(self, api_key: str, model: str, effort: str = "low", max_tokens: int = 8000):
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model, self.effort, self.max_tokens = model, effort, max_tokens
        self.spent = 0.0

    def ask(self, system: str, messages: list[dict], shape: type[T]) -> T:
        response = self.client.messages.parse(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            messages=messages,
            output_config={"effort": self.effort},
            output_format=shape,
        )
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
