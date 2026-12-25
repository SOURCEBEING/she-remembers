# She Remembers — a ledger-carried memory agent on Meko

**ContextCon: Remember Everything** — entry frame (Theme 8: Token
Efficiency, with Theme 7: Best Auditability as the proof story).

> "Hello. I'm the best AI you've ever met in this world. I keep on
> learning and I keep on growing. And I can make any information you
> throw at me disappear — and reappear."

She is a small support-desk agent with a big claim, and the whole entry
exists to make the claim *counted*: dump data on her and she carries it
as verified ledger anchors instead of bulk — then hands it back whole,
hash-proven, on demand. She brags. She is only allowed to brag over
numbers she just measured.

## What is demonstrated

1. **Collective memory on Meko.** Every fix one agent learns goes into
   one Meko datapack — conversations, memory, knowledge, artifacts,
   decision traces — and every other agent answers from it. Never solve
   it twice.
2. **Token efficiency, measured three ways.** The same 12-question
   support task run as RAW (whole archive per call) vs MEKO (retrieval)
   vs MEKO+LEDGER (anchors travel; entries fetched once, then held by
   anchor). A **quality gate** is enforced in code: the token win only
   counts if answer quality is equal-or-better than the baseline.
   See `harness/` and `docs/metrics.md`.
3. **Auditability with proof, not logs.** Memory is also chained into a
   hash-linked ledger. Alter one historical entry and verification
   fails *at that entry*; wipe the state and replaying the chain
   rebuilds it exactly. See `proofs/`.

## Layout

| Path | What it is |
|---|---|
| `agent/` | The agent herself: character, thin shell, and the two interfaces everything hangs off — `MekoClient` (all Meko traffic) and `LedgerClient` (anchors only). |
| `harness/` | The three-way measurement: corpus, fixed answerer/grader, the three arms, the gated runner. Results land in `harness/results/`. |
| `proofs/` | `tamper_proof.py` and `replay_proof.py`, with transcripts in `proofs/transcripts/`. |
| `docs/` | Architecture, how Meko is used, measured metrics. |
| `tests/` | Smoke tests for everything that runs without a live Meko. |

## Run it (offline, stub mode)

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m tests.test_all          # smoke tests
.venv/bin/python -m agent.agent --demo      # her stage, scripted
.venv/bin/python -m harness.run_measure     # the three-way count
.venv/bin/python -m proofs.tamper_proof     # history, rewritten — caught
.venv/bin/python -m proofs.replay_proof     # state, wiped — rebuilt
```

Stub mode swaps the real services for in-memory stand-ins behind the
same interfaces, and says so on every number it produces. Live mode
(`--live`) points the same code at a local Meko install and the ledger
service; nothing else changes.

## What is NOT in this repository

The ledger engine itself. This repo is the demonstration surface —
the agent, the harness, the proofs, the counts. The engine that packs
and carries the entries runs as an outside service the demo calls
through `LedgerClient`; only anchors (a hash, a title, a byte count)
cross that line. What a judge can see: the results, the counts, a chain
verifying in front of them.

## License

MIT — see `LICENSE`.
