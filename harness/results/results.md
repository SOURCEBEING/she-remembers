# Three-way measurement — results

**Mode: LIVE — real house ledger service, encrypted mode.** Tokenizer: tiktoken cl100k_base.

Task: 12 support questions answered by an agent who never saw the
cases, from shared context alone. Same questions, same fixed
answerer; only the way memory is carried changes between arms.

| Arm | Tokens carried | Correct |
|---|---|---|
| RAW (full archive every call) | 6,770 | 12/12 |
| MEKO (retrieval, full text every call) | 847 | 12/12 |
| MEKO+LEDGER (anchors travel, entries fetched once) | 763 | 12/12 |
| MEKO+LEDGER incl. one-time anchor list | 987 | — |

Anchor list (whole datapack, sent once per session): 224 tokens.

## The quality gate

Rule: the ledger arm's win counts only if its quality is equal-or-better than the RAW baseline.
Ledger arm 12/12 vs RAW 12/12 — gate **PASS**.
Token reduction vs RAW: 85.42%.

## Verdict: WIN COUNTS

Accounting: RAW sends the whole archive per call; MEKO sends its
top-3 hits' full text per call; MEKO+LEDGER sends the hits' anchor
lines per call plus the full text of any entry not already held —
an entry fetched once is held by anchor for the rest of the
session. Follow-up questions (4 of 12) are where that shows.
