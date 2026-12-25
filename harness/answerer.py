"""The fixed answerer and grader — identical for every arm.

The arms differ ONLY in what context they deliver. The answerer is a
deterministic extractor (no model): it finds the context chunk that
best matches the question and returns that chunk's "Fix:" sentence.
If the needed lesson never arrived in the context, the answerer says
so — and the grader fails it. That is the honest shape of the
measurement: context quality in, answer quality out, nothing hidden.

When a real model is paired (the contest allows any model), it replaces
this extractor behind the same signature and the harness re-runs
unchanged.
"""

from __future__ import annotations

import re

NO_CONTEXT = "I don't have that in my context."


def _terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def answer(question: str, chunks: list[str]) -> str:
    q = _terms(question)
    best, best_score = None, 0.0
    for chunk in chunks:
        score = len(q & _terms(chunk))
        if score > best_score:
            best, best_score = chunk, score
    if best is None:
        return NO_CONTEXT
    m = re.search(r"Fix: ([^.]+)\.", best)
    return m.group(1).strip() if m else NO_CONTEXT


def grade(answer_text: str, keywords: tuple) -> bool:
    a = answer_text.lower()
    return all(k.lower() in a for k in keywords)
