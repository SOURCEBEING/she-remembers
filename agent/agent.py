"""The agent herself — a super-small remembering agent.

Thin shell: all Meko traffic goes through MekoClient, all ledger traffic
through LedgerClient, all voice through Brain. Swap any of the three and
she still runs. She is small on purpose: the memory lives in the datapack
and the chain, not in her.

Her stage (ENTRY-ADDITIONS.md): they dump data on her; she makes it
disappear (carried as ledger anchors, counted live), hands it back whole
on demand (reappear, hash-proven), and brags — only over counted results.

Run the scripted stage:  python -m agent.agent --demo
Interactive shell:       python -m agent.agent
Live Meko:               MEKO_TOKEN=... python -m agent.agent --live
                         (RestMekoClient; only after Stage 1 verifies
                         the install and the client is smoke-tested.)
"""

from __future__ import annotations

import hashlib
import sys

try:  # package or script execution
    from .brain import Brain, CountedResult, ScriptedBrain
    from .character import GREETING, SYSTEM_TEXT, after_test_message
    from .ledger_client import HouseLedgerClient, LedgerClient, LocalDemoLedger
    from .meko_client import MekoClient, RestMekoClient, StubMekoClient, Trace
except ImportError:  # pragma: no cover
    from brain import Brain, CountedResult, ScriptedBrain
    from character import GREETING, SYSTEM_TEXT, after_test_message
    from ledger_client import HouseLedgerClient, LedgerClient, LocalDemoLedger
    from meko_client import MekoClient, RestMekoClient, StubMekoClient, Trace


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _extract_fix(question: str, text: str) -> str:
    """Pull the Fix sentence a hit carries for this question, so the
    scripted shell answers in sentences, not document dumps. A real
    model composes instead; the extraction keeps the offline stage
    honest — it can only say what the context actually says."""
    import re as _re
    sentences = _re.split(r"(?<=[.!])\s+", text.replace("\n", " "))
    fixes = [s for s in sentences if s.startswith("Fix:")]
    if not fixes:
        return text
    q = set(_re.findall(r"[a-z0-9]+", question.lower()))
    return max(fixes, key=lambda s: len(q & set(
        _re.findall(r"[a-z0-9]+", s.lower()))))


class Agent:
    def __init__(self, meko: MekoClient, ledger: LedgerClient, brain: Brain):
        self.meko = meko
        self.ledger = ledger
        self.brain = brain
        self.results: list[CountedResult] = []   # the only brag fuel
        self._dump_hash: str | None = None
        self._dump_anchor_count = 0

    # -- voice ---------------------------------------------------------------
    def greet(self) -> str:
        self.meko.conversation_add("assistant", GREETING)
        return GREETING

    def brag(self) -> str:
        """Brag over the latest counted results — and only those."""
        return self.brain.brag(self.results[-3:])

    # -- the disappear / reappear stage --------------------------------------
    def ingest_dump(self, title: str, text: str) -> list[CountedResult]:
        """Take a data dump: into the datapack, into the chain."""
        self.meko.knowledge_add(title, text)
        self.meko.artifact_put(title, text)
        self.meko.conversation_add("user", f"[data dump] {title}")
        anchor = self.ledger.append(title, text)
        self._dump_hash = _sha(text)
        self._dump_anchor_count = 1
        ok, _ = self.ledger.verify()
        out = [
            CountedResult("bytes thrown at me", f"{len(text.encode()):,}"),
            CountedResult("ledger entries chained", "1"),
            CountedResult("chain verified", "PASS" if ok else "FAIL"),
        ]
        self.results.extend(out)
        return out

    def disappear(self) -> list[CountedResult]:
        """Drop the bulk; carry only the anchors. Count what carrying costs."""
        anchors = self.ledger.anchors()
        carried = sum(len(a.entry_hash) + len(a.title) + 16 for a in anchors)
        total = sum(a.payload_bytes for a in anchors)
        out = [
            CountedResult("bytes of memory", f"{total:,}"),
            CountedResult("bytes I actually carry", f"{carried:,}"),
            CountedResult("weight gone", f"{(1 - carried / total) * 100:.2f}%"
                          if total else "0%"),
        ]
        self.results.extend(out)
        return out

    def reappear(self, index: int = 0) -> tuple[str, list[CountedResult]]:
        """Hand it back whole — and prove it is the same thing."""
        text = self.ledger.fetch(index)
        same = _sha(text) == self._dump_hash
        out = [
            CountedResult("bytes handed back", f"{len(text.encode()):,}"),
            CountedResult("fingerprint match", "MATCH" if same else "NO MATCH"),
        ]
        self.results.extend(out)
        return text, out

    # -- never solve it twice ---------------------------------------------------
    def answer(self, question: str) -> str:
        hits = self.meko.context_search(question, limit=3)
        if hits:
            reply = _extract_fix(question, hits[0].text)
            why = (f"answered from shared context ({hits[0].kind} "
                   f"{hits[0].ref}, relevance {hits[0].score:.2f}) — "
                   "learned once, used by every agent")
        else:
            reply = ("Nothing in shared context yet. Teach me once and "
                     "every agent here knows it from then on.")
            why = "no context hit; answered honestly, nothing invented"
        self.meko.conversation_add("user", question)
        self.meko.conversation_add("assistant", reply)
        self.meko.trace_record(Trace(question=question, reasoning=why,
                                     tool_calls=["context_search"],
                                     tokens=len(reply.split())))
        return reply

    def learn(self, fact: str, *, share: bool = True) -> str:
        ref = self.meko.memory_add(fact, shared=share)
        if share:
            self.meko.memory_promote(ref)
        self.ledger.append("memory", fact)
        return ref

    # -- the close ------------------------------------------------------------
    def close(self) -> str:
        return after_test_message()


# ---------------------------------------------------------------------------
# The scripted stage — the whole demo, deterministic, no model, stub Meko.
# This is also the smoke test: if this runs, the shell is sound.
# ---------------------------------------------------------------------------

DEMO_DUMP_TITLE = "The Winter Support Archive"
DEMO_DUMP = (
    "CASE 1041 — A customer in Duluth reports the Model K kettle tripping "
    "the breaker on first boil. Fix: replace the base fuse with the 13A "
    "ceramic part, batch C only. Verified by two field agents.\n"
    "CASE 1042 — Firmware 2.3.1 on the Model K kettle drops Wi-Fi after "
    "sleep. Fix: hold the power button 8 seconds to force the radio "
    "reset; permanent fix ships in 2.3.2.\n"
    "CASE 1043 — Refund window: 45 days for direct orders, 30 days for "
    "retail partners, no exceptions past window without a manager trace.\n"
) * 6


def run_demo(out=print) -> Agent:
    agent = Agent(StubMekoClient(), LocalDemoLedger(), ScriptedBrain())
    out(agent.greet())
    agent.ingest_dump(DEMO_DUMP_TITLE, DEMO_DUMP)
    out(agent.brag())
    agent.disappear()
    out(agent.brag())
    text, _ = agent.reappear(0)
    assert _sha(text) == _sha(DEMO_DUMP), "reappear must be byte-identical"
    out(agent.brag())
    out(agent.answer("What is the fix for the Model K kettle breaker trip?"))
    out(agent.close())
    return agent


def main(argv: list[str]) -> int:
    if "--demo" in argv:
        run_demo()
        return 0
    live = "--live" in argv
    meko: MekoClient = RestMekoClient() if live else StubMekoClient()
    ledger: LedgerClient = (HouseLedgerClient.from_env() if live
                            else LocalDemoLedger())
    agent = Agent(meko, ledger, ScriptedBrain())
    print(agent.greet())
    print("(commands: dump <text> · ask <question> · learn <fact> · "
          "reappear · quit)")
    for line in sys.stdin:
        line = line.strip()
        if not line or line == "quit":
            break
        cmd, _, rest = line.partition(" ")
        if cmd == "dump":
            agent.ingest_dump("user dump", rest)
            agent.disappear()
            print(agent.brag())
        elif cmd == "ask":
            print(agent.answer(rest))
        elif cmd == "learn":
            agent.learn(rest)
            print("Learned once. Every agent knows it now.")
        elif cmd == "reappear":
            text, _ = agent.reappear(0)
            print(text[:200])
            print(agent.brag())
    print(agent.close())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
