"""TAMPER PROOF — ENCRYPTED RUN.

The chain is sealed: every entry is AES-256-GCM ciphertext and the
chain links over the ciphertext. An attacker without the key cannot
rewrite an entry into a different *readable* entry at all — the most
they can do is corrupt bytes. So this proof flips exactly ONE byte of
one entry's ciphertext, in place, without re-chaining — and the chain
names the entry. Then, as a second detector, the entry refuses to open
at all: the seal itself rejects it.

The transcript shows verdicts, counts, head (short form) and sealed
sizes only — never a content byte. That is the point of the encrypted
run: the proof is public, the contents are not.

    HOUSE_LEDGER_MODE=encrypted ~/.venv-mtk/bin/python -m proofs.tamper_proof_enc

Runs against its own throwaway proof chain (env HOUSE_LEDGER_CHAIN may
point elsewhere); writes proofs/transcripts/tamper-enc.txt and exits 0
only if the tamper is detected at exactly the flipped entry.
"""

from __future__ import annotations

import os
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from agent.ledger_client import HouseLedgerClient
from proofs.tamper_proof import ENTRIES

OUT = pathlib.Path(__file__).with_name("transcripts") / "tamper-enc.txt"


def run(client: HouseLedgerClient, out=print) -> bool:
    for title, payload in ENTRIES:
        client.append(title, payload)
    ok, _ = client.verify()
    sizes = [client.stored_bytes(i) for i in range(len(ENTRIES))]
    head = client.state()["head"]
    out(f"Sealed chain built: {len(ENTRIES)} entries, every entry "
        f"encrypted (AES-256-GCM), chain linked over the ciphertext.")
    out(f"Sealed entry sizes (bytes): {sizes}. "
        f"Head: {head[:16]}…  Verify: {'PASS' if ok else 'FAIL'}")
    if not ok:
        return False

    target = 1
    out(f"An attacker flips ONE byte inside entry #{target}'s "
        "ciphertext — no key, no re-chaining. Nothing about the entry "
        "can be read, before or after; only its size is public: "
        f"{sizes[target]} bytes sealed.")
    client._tamper_for_proof(target, "")

    ok, bad = client.verify()
    out(f"Verify again: {'PASS' if ok else 'FAIL'} — "
        f"first broken link at entry #{bad}.")
    refused = False
    try:
        client.fetch(target)
    except Exception:
        refused = True
    out(f"Opening entry #{target} directly: "
        f"{'REFUSED — the seal itself rejects it (second detector)' if refused else 'opened (unexpected)'}")
    out("Two independent detectors, one flipped byte, exact address. "
        "The proof is public; the contents never were.")
    return (not ok) and bad == target and refused


def main() -> int:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="tamper-enc-"))
    client = HouseLedgerClient(
        chain_path=tmp / "proof-chain.enc.json",
        key_path=os.environ.get("HOUSE_LEDGER_KEY"),
        mode="encrypted")
    lines: list[str] = []
    ok = run(client, out=lines.append)
    lines.append(f"\nTAMPER PROOF (ENCRYPTED RUN): "
                 f"{'DEMONSTRATED' if ok else 'FAILED'} — real house "
                 "ledger service, sealed chain, one flipped byte caught "
                 "at its exact entry; contents never shown.")
    text = "\n".join(lines) + "\n"
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(text)
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
