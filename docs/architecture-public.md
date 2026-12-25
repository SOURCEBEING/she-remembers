# Architecture (public)

```
            ┌──────────────────────────────────────────────┐
            │                 THE AGENT                    │
            │  character · brag discipline · thin shell    │
            └───────┬──────────────────────┬───────────────┘
                    │ MekoClient           │ LedgerClient
                    │ (all Meko traffic)   │ (anchors only)
            ┌───────▼──────────────┐ ┌─────▼────────────────┐
            │   MEKO DATAPACK      │ │   LEDGER SERVICE     │
            │   conversations      │ │   (outside this      │
            │   memory             │ │    repo — called,    │
            │   knowledge          │ │    never contained)  │
            │   artifacts          │ └──────────────────────┘
            │   decision traces    │
            └──────────────────────┘
```

**One interface per outside world.** Every Meko call in the entry goes
through `agent/meko_client.py`; every ledger call through
`agent/ledger_client.py`. Each has a stub implementation (in-memory,
deterministic) for offline runs and a real one for the live demo, so
the agent, the harness and the proofs never change when the services
arrive — only the client does.

**What travels.** Between agents, memory moves two ways: as Meko
retrieval results (full text) or as ledger anchors (index, title, short
hash, byte count). The harness measures both, per call, with the same
tokenizer, on the same task. An entry fetched once is held by its
anchor for the rest of the session; a follow-up about it costs the
anchor alone.

**Where the proof lives.** The datapack holds the *content*; the chain
holds the *order and integrity* of what was learned. A decision trace
in Meko says what the agent did; the chain proves the record of it was
not rewritten afterwards — verification either passes, or names the
first entry where history was altered. State is a function of the
chain, so replaying the entries rebuilds the state exactly: audit and
resume are the same act.

**The brag rule, as an architectural constraint.** The agent's voice
layer (`agent/brain.py`) can only construct brag lines from
`CountedResult` objects produced by the current session. There is no
code path by which she states a number she did not measure.
