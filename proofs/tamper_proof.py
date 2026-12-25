"""TAMPER PROOF — change one historical entry, and the chain itself
shows it, and shows exactly where.

Runs against any LedgerClient. Default: LocalDemoLedger (the generic
stand-in) so it runs today; at demo time the same script runs against
the real ledger service behind the same interface.

    ~/.venv-mtk/bin/python -m proofs.tamper_proof

Writes proofs/transcripts/tamper.txt and exits 0 only if the tamper is
detected at exactly the altered index.
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from agent.ledger_client import LedgerClient, LocalDemoLedger

OUT = pathlib.Path(__file__).with_name("transcripts") / "tamper.txt"

ENTRIES = [
    ("case-1041", "Kettle breaker fix: 13A ceramic fuse F-13C."),
    ("case-1042", "Kettle Wi-Fi fix: hold power 8 seconds, radio reset."),
    ("ruling-07", "Refund window: 45 days direct, 30 days retail."),
    ("case-1043", "Toaster gasket fix: silicone gasket G-T2."),
]


def run(ledger: LedgerClient, out=print) -> bool:
    for title, payload in ENTRIES:
        ledger.append(title, payload)
    ok, _ = ledger.verify()
    out(f"Chain built: {len(ENTRIES)} entries. Verify: "
        f"{'PASS' if ok else 'FAIL'}")
    if not ok:
        return False

    target = 1
    out(f"An attacker quietly rewrites history: entry #{target} "
        f"('{ENTRIES[target][0]}') is altered in place — "
        "the fix now reads 'hold power 2 seconds'.")
    ledger._tamper_for_proof(target,  # the stand-in's proof hook
                             "Kettle Wi-Fi fix: hold power 2 seconds.")

    ok, bad = ledger.verify()
    out(f"Verify again: {'PASS' if ok else 'FAIL'} — "
        f"first broken link at entry #{bad}.")
    out("The chain does not say 'something is wrong somewhere.' It says "
        "WHERE. That is the whole demonstration.")
    return (not ok) and bad == target


def main() -> int:
    lines: list[str] = []
    ok = run(LocalDemoLedger(), out=lines.append)
    lines.append(f"\nTAMPER PROOF: {'DEMONSTRATED' if ok else 'FAILED'} "
                 "(LocalDemoLedger stand-in — rerun against the live "
                 "ledger service at demo time; same script, same check).")
    text = "\n".join(lines) + "\n"
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(text)
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
