"""REPLAY PROOF — wipe the state, replay the entries, and the state
that comes back is the state that left, proven by its head hash.

Theme 7's brief asks for "replay and resume." This is it, literally:
state is a function of the chain, so the chain alone rebuilds it.

    ~/.venv-mtk/bin/python -m proofs.replay_proof

Writes proofs/transcripts/replay.txt and exits 0 only if the replayed
state matches the original state exactly.
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from agent.ledger_client import LedgerClient, LocalDemoLedger
from proofs.tamper_proof import ENTRIES

OUT = pathlib.Path(__file__).with_name("transcripts") / "replay.txt"


def run(ledger: LedgerClient, out=print) -> bool:
    for title, payload in ENTRIES:
        ledger.append(title, payload)
    before = ledger.state()
    out(f"State built from {before['entries']} entries. "
        f"Head: {before['head'][:16]}…")
    out("The state is now wiped. Only the chain remains.")
    after = ledger.replay()
    out(f"Replayed from the chain alone. Head: {after['head'][:16]}…")
    same = before == after
    out(f"Rebuilt state identical to the original: "
        f"{'YES — exact match' if same else 'NO'}")
    out("Nothing was restored from a backup. The entries THEMSELVES are "
        "the state, replayed in order. Resume is not a feature bolted "
        "on; it is what a chain is.")
    return same


def main() -> int:
    lines: list[str] = []
    ok = run(LocalDemoLedger(), out=lines.append)
    lines.append(f"\nREPLAY PROOF: {'DEMONSTRATED' if ok else 'FAILED'} "
                 "(LocalDemoLedger stand-in — rerun against the live "
                 "ledger service at demo time; same script, same check).")
    text = "\n".join(lines) + "\n"
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(text)
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
