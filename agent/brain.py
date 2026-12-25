"""The model behind the agent — one interface, swappable.

ScriptedBrain runs the whole demo deterministically with no model at
all: it routes the demo's known beats (greet, ingest, disappear,
reappear, answer-from-context, brag, close). A real model client
(Claude, or any MCP-paired model) implements the same interface and
drops in without touching agent.py.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class CountedResult:
    """A measured fact from this session. The ONLY thing she brags over."""
    label: str
    value: str

    def line(self) -> str:
        return f"{self.label}: {self.value}"


class Brain(ABC):
    @abstractmethod
    def brag(self, results: list[CountedResult]) -> str:
        """Swagger, strictly over the counted results handed in."""


class ScriptedBrain(Brain):
    """Deterministic, model-free. Every brag line is built from the
    CountedResults it is given — it cannot invent a number."""

    def brag(self, results: list[CountedResult]) -> str:
        if not results:
            return "Watch me work — then I'll tell you what I did, with numbers."
        facts = "; ".join(r.line() for r in results)
        return f"Count it: {facts}. Nobody else in this contest carries memory like that."
