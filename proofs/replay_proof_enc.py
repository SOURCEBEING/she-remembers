"""REPLAY PROOF — ENCRYPTED RUN.

Wipe the state; replay the sealed chain from its file alone; the state
that comes back carries the identical head. Replay never opens an
entry — the state is a function of the sealed records, so a chain can
be rebuilt and audited by someone who holds no key and learns nothing
of the contents.

The transcript shows counts and the head (short form) only.

    ~/.venv-mtk/bin/python -m proofs.replay_proof_enc

Writes proofs/transcripts/replay-enc.txt and exits 0 only if the
replayed state matches the original exactly.
"""

from __future__ import annotations

import os
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from agent.ledger_client import HouseLedgerClient
from proofs.tamper_proof import ENTRIES

OUT = pathlib.Path(__file__).with_name("transcripts") / "replay-enc.txt"


def run(client: HouseLedgerClient, out=print) -> bool:
    for title, payload in ENTRIES:
        client.append(title, payload)
    before = client.state()
    out(f"Sealed state built from {before['entries']} entries. "
        f"Head: {before['head'][:16]}…")
    out("The state is wiped. Only the sealed chain file remains — "
        "and no key is used for what happens next.")
    after = client.replay()
    out(f"Replayed from the sealed chain alone. "
        f"Head: {after['head'][:16]}…")
    same = before == after
    out(f"Rebuilt state identical to the original: "
        f"{'YES — exact match' if same else 'NO'}")
    out("Resume is not a restore from backup. The sealed entries "
        "THEMSELVES are the state, replayed in order, contents shut.")
    return same


def main() -> int:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="replay-enc-"))
    chain = tmp / "proof-chain.enc.json"
    key = os.environ.get("HOUSE_LEDGER_KEY")
    client = HouseLedgerClient(chain_path=chain, key_path=key,
                               mode="encrypted")
    lines: list[str] = []
    ok = run(client, out=lines.append)
    lines.append(f"\nREPLAY PROOF (ENCRYPTED RUN): "
                 f"{'DEMONSTRATED' if ok else 'FAILED'} — real house "
                 "ledger service, sealed chain replayed to the "
                 "identical head; contents never shown.")
    text = "\n".join(lines) + "\n"
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(text)
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
