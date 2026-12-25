"""The three-way measurement — Theme 8's brief, run as code:
a real multi-agent task, a measured baseline, a measured with-Meko run,
quality kept equal — plus the third arm, Meko+ledger.

THE QUALITY GATE IS A CHECK, NOT A CLAIM: the ledger arm's token win is
only counted if its answer quality is equal-or-better than the RAW
baseline's. The script computes the gate and prints PASS/FAIL; a failed
gate writes "WIN DOES NOT COUNT" on the results table itself.

Modes:
  stub (default) — StubMekoClient + LocalDemoLedger. Validates the whole
    pipeline and produces real counts OF THE STUB RUN. Labelled STUB
    MODE everywhere; these are not the contest numbers.
  live — RestMekoClient + the real house ledger service behind
    LedgerClient (HouseLedgerClient; HOUSE_LEDGER_MODE selects plain or
    encrypted). Same code, same gate.

Run:  ~/.venv-mtk/bin/python -m harness.run_measure [--live]
Out:  harness/results/results.{md,json,csv}
"""

from __future__ import annotations

import csv
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from agent.ledger_client import (HouseLedgerClient, LedgerClient,
                                 LocalDemoLedger)
from agent.meko_client import MekoClient, RestMekoClient, StubMekoClient
from harness.answerer import answer, grade
from harness.arms import LedgerArm, MekoArm, RawArm
from harness.corpus import LESSONS, LESSON_BY_KEY, QUESTIONS

RESULTS = pathlib.Path(__file__).with_name("results")

try:
    import tiktoken
    _ENC = tiktoken.get_encoding("cl100k_base")

    def count_tokens(text: str) -> int:
        return len(_ENC.encode(text))

    TOKENIZER = "tiktoken cl100k_base"
except ImportError:  # pragma: no cover — tiktoken is in requirements.txt
    def count_tokens(text: str) -> int:
        return round(len(text.split()) * 1.33)

    TOKENIZER = "word-estimate FALLBACK (tiktoken missing)"


def seed(meko: MekoClient, ledger: LedgerClient) -> None:
    """Agent A's winter work: every lesson into the datapack AND the chain."""
    for lesson in LESSONS:
        meko.knowledge_add(lesson.title, lesson.body)
        ledger.append(lesson.title, lesson.body)


def run_arm(arm, questions) -> list[dict]:
    rows = []
    for question, key in questions:
        chunks, carried = arm.context_for(question)
        ans = answer(question, chunks)
        rows.append({
            "question": question,
            "key": key,
            "tokens": count_tokens(carried),
            "correct": grade(ans, LESSON_BY_KEY[key].keywords),
            "answer": ans,
        })
    return rows


def main(argv: list[str]) -> int:
    live = "--live" in argv
    meko: MekoClient = RestMekoClient() if live else StubMekoClient()
    if live:
        ledger: LedgerClient = HouseLedgerClient.from_env()
        mode = (f"LIVE — real house ledger service, {ledger.mode} mode")
    else:
        ledger = LocalDemoLedger()  # stub mode: the labelled stand-in
        mode = "STUB MODE — pipeline validation, not contest numbers"
    seed(meko, ledger)

    arms = [RawArm(), MekoArm(meko), LedgerArm(meko, ledger)]
    all_rows = {arm.name: run_arm(arm, QUESTIONS) for arm in arms}
    anchor_list_tokens = count_tokens(arms[2].anchor_list_text)

    summary = {}
    for name, rows in all_rows.items():
        summary[name] = {
            "total_tokens": sum(r["tokens"] for r in rows),
            "correct": sum(r["correct"] for r in rows),
            "questions": len(rows),
        }
    raw = summary[arms[0].name]
    led = summary[arms[2].name]
    led_total_with_list = led["total_tokens"] + anchor_list_tokens

    # ---- THE QUALITY GATE -------------------------------------------------
    gate_pass = led["correct"] >= raw["correct"]
    reduction_vs_raw = (1 - led_total_with_list / raw["total_tokens"]) * 100
    win_counts = gate_pass and led_total_with_list < raw["total_tokens"]

    RESULTS.mkdir(exist_ok=True)
    payload = {
        "mode": mode, "tokenizer": TOKENIZER,
        "anchor_list_tokens_once_per_session": anchor_list_tokens,
        "summary": summary,
        "ledger_total_incl_anchor_list": led_total_with_list,
        "quality_gate": {
            "rule": "ledger-arm quality must be >= RAW baseline quality",
            "ledger_correct": led["correct"], "raw_correct": raw["correct"],
            "gate_pass": gate_pass, "win_counts": win_counts,
            "token_reduction_vs_raw_pct": round(reduction_vs_raw, 2),
        },
        "rows": all_rows,
    }
    (RESULTS / "results.json").write_text(json.dumps(payload, indent=2))

    with open(RESULTS / "results.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["arm", "question", "tokens", "correct"])
        for name, rows in all_rows.items():
            for r in rows:
                w.writerow([name, r["question"], r["tokens"], r["correct"]])

    lines = [
        "# Three-way measurement — results",
        "",
        f"**Mode: {mode}.** Tokenizer: {TOKENIZER}.",
        "",
        "Task: 12 support questions answered by an agent who never saw the",
        "cases, from shared context alone. Same questions, same fixed",
        "answerer; only the way memory is carried changes between arms.",
        "",
        "| Arm | Tokens carried | Correct |",
        "|---|---|---|",
    ]
    for name, s in summary.items():
        lines.append(f"| {name} | {s['total_tokens']:,} | {s['correct']}/{s['questions']} |")
    lines += [
        f"| MEKO+LEDGER incl. one-time anchor list | {led_total_with_list:,} | — |",
        "",
        f"Anchor list (whole datapack, sent once per session): "
        f"{anchor_list_tokens:,} tokens.",
        "",
        "## The quality gate",
        "",
        f"Rule: the ledger arm's win counts only if its quality is "
        f"equal-or-better than the RAW baseline.",
        f"Ledger arm {led['correct']}/{led['questions']} vs RAW "
        f"{raw['correct']}/{raw['questions']} — gate "
        f"**{'PASS' if gate_pass else 'FAIL'}**.",
        f"Token reduction vs RAW: {reduction_vs_raw:.2f}%.",
        "",
        f"## Verdict: {'WIN COUNTS' if win_counts else 'WIN DOES NOT COUNT'}",
        "",
        "Accounting: RAW sends the whole archive per call; MEKO sends its",
        "top-3 hits' full text per call; MEKO+LEDGER sends the hits' anchor",
        "lines per call plus the full text of any entry not already held —",
        "an entry fetched once is held by anchor for the rest of the",
        "session. Follow-up questions (4 of 12) are where that shows.",
    ]
    (RESULTS / "results.md").write_text("\n".join(lines) + "\n")

    print("\n".join(lines))
    return 0 if win_counts else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
