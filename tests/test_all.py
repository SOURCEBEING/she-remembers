"""Smoke tests — everything that can be tested without a live Meko.

    ~/.venv-mtk/bin/python -m tests.test_all

Exits non-zero on the first failure. Covers: her greeting and closing
words are the agreed words; the disappear/reappear stage is byte-exact;
the brag rule (no counted result, no numbers); the tamper and replay
proofs demonstrate; the harness gate passes in stub mode.
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from agent.agent import DEMO_DUMP, Agent, run_demo  # noqa: E402
from agent.brain import CountedResult, ScriptedBrain  # noqa: E402
from agent.character import GREETING, after_test_message  # noqa: E402
from agent.ledger_client import LocalDemoLedger  # noqa: E402
from agent.meko_client import StubMekoClient  # noqa: E402
from proofs import replay_proof, tamper_proof  # noqa: E402


def check(name: str, cond: bool) -> None:
    print(f"{'PASS' if cond else 'FAIL'}  {name}")
    if not cond:
        raise SystemExit(1)


def main() -> int:
    # Her words are the agreed words.
    check("greeting is the agreed greeting",
          GREETING.startswith("Hello. I'm the best AI you've ever met"))
    closing = after_test_message()
    check("closing carries the Stripe door",
          "buy.stripe.com/aFa4gz3H33MwflmagL2ZO00" in closing)
    check("closing names the builder",
          "Alexander Faruke Clouden" in closing and "smartphone" in closing)

    # The brag rule: no counted results -> no numbers in her mouth.
    brag = ScriptedBrain().brag([])
    check("empty-handed brag contains no digits",
          not any(c.isdigit() for c in brag))
    brag = ScriptedBrain().brag([CountedResult("bytes in", "1,000")])
    check("brag quotes the counted result verbatim", "1,000" in brag)

    # The stage: disappear -> reappear is byte-exact and hash-proven.
    agent = Agent(StubMekoClient(), LocalDemoLedger(), ScriptedBrain())
    agent.ingest_dump("t", DEMO_DUMP)
    agent.disappear()
    text, results = agent.reappear(0)
    check("reappear is byte-identical", text == DEMO_DUMP)
    check("fingerprint reported MATCH",
          any(r.value == "MATCH" for r in results))

    # Never solve it twice: a learned fix is found by search.
    agent.learn("The Model Z zipper fix: replace slider Z-9.")
    ans = agent.answer("What is the Model Z zipper fix?")
    check("learned fact answers a later question", "Z-9" in ans)

    # The proofs demonstrate.
    check("tamper proof", tamper_proof.run(LocalDemoLedger(), out=lambda *a: None))
    check("replay proof", replay_proof.run(LocalDemoLedger(), out=lambda *a: None))

    # The full scripted stage runs end to end.
    run_demo(out=lambda *a: None)
    check("scripted demo stage", True)

    print("\nALL SMOKE TESTS PASS (stub mode)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
