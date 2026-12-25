"""The three arms. Each produces, per question, (context_chunks,
carried_text) — the chunks the answerer may use, and the exact text
whose tokens are counted as the cost of carrying memory for that call.

Accounting rules (stated on the results table, no hidden moves):
- RAW sends the whole archive on every call.
- MEKO sends the full text of its top-3 retrieval hits on every call.
- MEKO+LEDGER uses Meko's retrieval to find the hits, but what travels
  per call is: the hits' anchor lines, plus the full text of any hit
  not already held. An entry fetched once is held by its anchor for
  the rest of the session — a follow-up about it costs the anchor
  alone. The full anchor list for the datapack is sent once per
  session and reported as its own line, never buried in a per-call sum.
"""

from __future__ import annotations

import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from agent.ledger_client import LedgerClient
from agent.meko_client import MekoClient
from harness.corpus import LESSONS, anchor_line, corpus_text


class RawArm:
    name = "RAW (full archive every call)"

    def __init__(self) -> None:
        self._chunks = [f"{l.title}\n{l.body}" for l in LESSONS]

    def context_for(self, question: str) -> tuple[list[str], str]:
        return self._chunks, corpus_text() + "\n" + question


class MekoArm:
    name = "MEKO (retrieval, full text every call)"

    def __init__(self, meko: MekoClient) -> None:
        self.meko = meko

    def context_for(self, question: str) -> tuple[list[str], str]:
        hits = self.meko.context_search(question, limit=3)
        chunks = [h.text for h in hits]
        return chunks, "\n\n".join(chunks) + "\n" + question


class LedgerArm:
    name = "MEKO+LEDGER (anchors travel, entries fetched once)"

    def __init__(self, meko: MekoClient, ledger: LedgerClient) -> None:
        self.meko = meko
        self.ledger = ledger
        self._held: dict[int, str] = {}          # index -> full text held
        self._title_to_index = {l.title: i for i, l in enumerate(LESSONS)}
        anchors = ledger.anchors()
        self.anchor_list_text = "\n".join(
            anchor_line(a.index, a.title, a.entry_hash) for a in anchors)

    def context_for(self, question: str) -> tuple[list[str], str]:
        hits = self.meko.context_search(question, limit=3)
        sent: list[str] = []
        chunks: list[str] = []
        anchors = {a.title: a for a in self.ledger.anchors()}
        for hit in hits:
            anchor = anchors.get(self._title_for_ref(hit))
            if anchor is None:
                # A hit with no ledger entry still travels as text —
                # counted honestly, never hidden.
                sent.append(hit.text)
                chunks.append(hit.text)
                continue
            sent.append(anchor_line(anchor.index, anchor.title, anchor.entry_hash))
            if anchor.index not in self._held:
                text = self.ledger.fetch(anchor.index)
                self._held[anchor.index] = text
                sent.append(text)
            chunks.append(self._held[anchor.index])
        return chunks, "\n".join(sent) + "\n" + question

    def _title_for_ref(self, hit) -> str:
        # Knowledge hits in this harness are the lessons themselves,
        # stored under their titles; match by the hit's text identity.
        for lesson in LESSONS:
            if hit.text == f"{lesson.title}\n{lesson.body}" or hit.text == lesson.body:
                return lesson.title
        return hit.text.split("\n")[0]
