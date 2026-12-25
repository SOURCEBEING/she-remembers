# How this entry uses Meko

Meko is the context layer — not a checkbox. All five parts of the
datapack are exercised:

| Datapack part | How she uses it |
|---|---|
| **Conversations** | Every exchange with her is persisted (`conversation_add`), so a later agent inherits the whole conversation, not a summary of it. |
| **Memory** | Fixes and facts are stored as memories (`memory_add`); the good ones are **promoted to shared** (`memory_promote`) — the moment one agent's learning becomes every agent's advantage. |
| **Knowledge** | Case archives and documents are ingested (`knowledge_add`) and found again by hybrid search. |
| **Artifacts** | Finished work — the data dumps she is handed, the reports she produces — is stored whole (`artifact_put`/`artifact_get`) and handed to the next agent as an artifact, not pasted into a prompt. |
| **Decision traces** | Every answer records its question, its reasoning, its tool calls and its token cost (`trace_record`). "Why did the agent do that?" is a lookup, not an investigation. |

**The one call that matters most:** `context_search` — one search
across memory, knowledge and past conversations, with relevance scores.
She searches *before* solving, every time. That single habit is the
difference between a team of agents and a pile of amnesiacs.

**Sharing, concretely:** Agent A works the winter support cases and
stores twelve fixes. Agent B, started fresh, answers twelve customer
questions — including follow-ups — from the shared datapack alone.
That session is the harness task (`harness/corpus.py`).

**Deployment:** local Meko (open source, Apache 2.0) on the demo
machine; the entry drives it over REST through one client class
(`agent/meko_client.py::RestMekoClient`). The same client also speaks
to Meko Cloud by configuration.
