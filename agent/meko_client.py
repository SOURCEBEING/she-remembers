"""Meko access — ONE clean interface.

Every Meko call in this entry goes through MekoClient. Two implementations:

* StubMekoClient — an in-memory emulation of a Meko datapack (memory,
  knowledge, conversations, artifacts, decision traces) so the whole entry
  runs and is testable before a live Meko is connected. Its search is a
  simple keyword-overlap scorer — a stand-in, labelled as such everywhere
  its numbers are used.
* RestMekoClient — the real thing. Written first against Meko's
  documented REST surface; live-verified in Stage 3 (2026-12-24)
  against Meko 1.20261215.0, where the local REST memory/knowledge
  surface proved partial — so this client drives the local MCP
  endpoint instead (the fallback the Stage 2 checklist named), which
  Stage 1 proved end-to-end. All drift fixes live in this one file.

Nothing else in the entry imports HTTP or knows Meko's wire format.
"""

from __future__ import annotations

import base64
import json
import os
import re
import tempfile
import time
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


# --------------------------------------------------------------------------
# Data shapes (mirroring what a datapack holds: conversations, memory,
# knowledge, decision traces, artifacts — the five things Meko scores on).
# --------------------------------------------------------------------------

@dataclass
class SearchHit:
    kind: str            # "memory" | "knowledge" | "conversation"
    ref: str             # stable reference inside the datapack
    text: str
    score: float         # 0..1 relevance, like Meko's context_search


@dataclass
class Trace:
    question: str
    reasoning: str
    tool_calls: list = field(default_factory=list)
    tokens: int = 0


class MekoClient(ABC):
    """The whole Meko surface this entry uses. Swap implementations freely."""

    # -- memory ------------------------------------------------------------
    @abstractmethod
    def memory_add(self, text: str, *, shared: bool = False) -> str:
        """Store a durable fact. Returns its reference."""

    @abstractmethod
    def memory_search(self, query: str, limit: int = 5) -> list[SearchHit]:
        """Search memory only."""

    @abstractmethod
    def memory_promote(self, ref: str) -> None:
        """Promote a private memory to shared (every agent can use it)."""

    # -- knowledge ---------------------------------------------------------
    @abstractmethod
    def knowledge_add(self, title: str, text: str) -> str:
        """Ingest a document into the knowledge base. Returns its reference."""

    # -- conversations -----------------------------------------------------
    @abstractmethod
    def conversation_add(self, role: str, text: str) -> None:
        """Append a message to the persisted conversation."""

    # -- unified context search --------------------------------------------
    @abstractmethod
    def context_search(self, query: str, limit: int = 5) -> list[SearchHit]:
        """One call across memory, knowledge and past conversations."""

    # -- artifacts -----------------------------------------------------------
    @abstractmethod
    def artifact_put(self, name: str, text: str) -> str:
        """Store a versioned artifact. Returns its reference."""

    @abstractmethod
    def artifact_get(self, ref: str) -> str:
        """Retrieve an artifact whole."""

    # -- decision traces -----------------------------------------------------
    @abstractmethod
    def trace_record(self, trace: Trace) -> None:
        """Record why an answer was given (reasoning + tools + tokens)."""


# --------------------------------------------------------------------------
# Stub — in-memory datapack emulation for offline runs and tests.
# --------------------------------------------------------------------------

def _terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _overlap_score(query: str, text: str) -> float:
    q, t = _terms(query), _terms(text)
    if not q:
        return 0.0
    return len(q & t) / len(q)


class StubMekoClient(MekoClient):
    """In-memory datapack. Deterministic. Labelled STUB wherever used."""

    def __init__(self) -> None:
        self._memory: dict[str, dict] = {}
        self._knowledge: dict[str, dict] = {}
        self._artifacts: dict[str, str] = {}
        self._conversation: list[tuple[str, str]] = []
        self._traces: list[Trace] = []
        self._seq = 0

    def _next(self, prefix: str) -> str:
        self._seq += 1
        return f"{prefix}-{self._seq:04d}"

    def memory_add(self, text: str, *, shared: bool = False) -> str:
        ref = self._next("mem")
        self._memory[ref] = {"text": text, "shared": shared}
        return ref

    def memory_search(self, query: str, limit: int = 5) -> list[SearchHit]:
        hits = [
            SearchHit("memory", ref, m["text"], _overlap_score(query, m["text"]))
            for ref, m in self._memory.items()
        ]
        return sorted((h for h in hits if h.score > 0), key=lambda h: -h.score)[:limit]

    def memory_promote(self, ref: str) -> None:
        self._memory[ref]["shared"] = True

    def knowledge_add(self, title: str, text: str) -> str:
        ref = self._next("kb")
        self._knowledge[ref] = {"title": title, "text": text}
        return ref

    def conversation_add(self, role: str, text: str) -> None:
        self._conversation.append((role, text))

    def context_search(self, query: str, limit: int = 5) -> list[SearchHit]:
        hits: list[SearchHit] = list(self.memory_search(query, limit=10_000))
        for ref, doc in self._knowledge.items():
            s = _overlap_score(query, doc["title"] + " " + doc["text"])
            if s > 0:
                hits.append(SearchHit("knowledge", ref, doc["text"], s))
        for i, (role, text) in enumerate(self._conversation):
            s = _overlap_score(query, text)
            if s > 0:
                hits.append(SearchHit("conversation", f"conv-{i}", text, s * 0.9))
        return sorted(hits, key=lambda h: -h.score)[:limit]

    def artifact_put(self, name: str, text: str) -> str:
        ref = self._next("art")
        self._artifacts[ref] = text
        return ref

    def artifact_get(self, ref: str) -> str:
        return self._artifacts[ref]

    def trace_record(self, trace: Trace) -> None:
        self._traces.append(trace)


# --------------------------------------------------------------------------
# Real client — drives a live Meko over its MCP endpoint.
# Live-verified 2026-12-24 (Stage 3) against Meko 1.20261215.0.
#
# Why MCP, not the REST paths this class was first written against: on
# the local install the REST surface is datapack-scoped and partial —
# POST /datapacks/{id}/memories and /datapacks/{id}/search exist, but
# knowledge ingest, conversations and artifacts have no REST home
# (404). The MCP endpoint at {server}/mcp carries the full surface and
# is the road Stage 1 proved (INSTALL-LOG.md). The fallback the Stage 2
# checklist named is therefore the implementation: same class, same
# interface, MCP underneath. Endpoint drift stays fixed in this file.
#
# Session shape: every MCP tool call needs a conversation_id, and the
# honest unit of isolation is a datapack, so each client instance
# lazily opens its own session — bootstrap conversation -> fresh
# datapack -> working conversation inside it. Set MEKO_DATAPACK_ID to
# reuse an existing datapack instead of creating a fresh one.
# --------------------------------------------------------------------------

class RestMekoClient(MekoClient):
    """Talks to a real Meko over MCP (streamable HTTP, JSON-RPC).

    Local install (the Stage 1 road): server http://127.0.0.1:7777,
    token from `meko token`. Configure via env MEKO_BASE_URL /
    MEKO_TOKEN / MEKO_DATAPACK_ID, or constructor args. A base URL
    ending in /api/v1 (the REST form) is accepted and normalised to
    the server root; the MCP endpoint is {root}/mcp.
    """

    def __init__(self, base_url: str | None = None, token: str | None = None,
                 datapack_id: str | None = None) -> None:
        base = (base_url or os.environ.get("MEKO_BASE_URL")
                or "http://127.0.0.1:7777/api/v1").rstrip("/")
        if base.endswith("/api/v1"):
            base = base[: -len("/api/v1")]
        self.mcp_url = os.environ.get("MEKO_MCP_URL") or base + "/mcp"
        self.token = token or os.environ.get("MEKO_TOKEN") or ""
        self._datapack_id = (datapack_id
                             or os.environ.get("MEKO_DATAPACK_ID") or None)
        self._session_id: str | None = None
        self._rpc_id = 0
        self._conversation_id: str | None = None
        self._started = False
        self._conv_buffer: list[tuple[str, str]] = []
        self._trace_notes: dict[str, Trace] = {}
        self._tmpdir: str | None = None

    # -- MCP plumbing -------------------------------------------------------

    def _rpc(self, method: str, params: dict | None = None,
             notify: bool = False):
        body: dict = {"jsonrpc": "2.0", "method": method}
        if not notify:
            self._rpc_id += 1
            body["id"] = self._rpc_id
        if params is not None:
            body["params"] = params
        headers = {"Content-Type": "application/json",
                   "Accept": "application/json, text/event-stream"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id
        req = urllib.request.Request(
            self.mcp_url, method="POST",
            data=json.dumps(body).encode(), headers=headers)
        with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 (own server)
            sid = resp.headers.get("Mcp-Session-Id")
            if sid:
                self._session_id = sid
            raw = resp.read().decode()
        if not raw:
            return {}
        if raw.startswith("event:") or "\ndata:" in raw[:64]:
            for line in raw.splitlines():
                if line.startswith("data:"):
                    return json.loads(line[5:])
            return {}
        return json.loads(raw)

    def _tool(self, name: str, args: dict):
        out = self._rpc("tools/call", {"name": name, "arguments": args})
        if "error" in out:  # JSON-RPC level error
            raise RuntimeError(f"Meko MCP {name}: {out['error']}")
        result = out.get("result", {})
        payload = None
        sc = result.get("structuredContent")
        if isinstance(sc, dict) and "result" in sc:
            payload = sc["result"]
        elif result.get("content"):
            for item in result["content"]:
                if item.get("type") == "text":
                    payload = item["text"]
                    break
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except json.JSONDecodeError:
                pass
        if result.get("isError"):
            raise RuntimeError(f"Meko MCP {name} failed: {payload}")
        if isinstance(payload, dict) and payload.get("error"):
            raise RuntimeError(f"Meko MCP {name}: {payload['error']} "
                               f"{payload.get('detail', '')}".strip())
        return payload if payload is not None else {}

    def _start(self) -> None:
        if self._started:
            return
        self._rpc("initialize", {
            "protocolVersion": "2024-11-05", "capabilities": {},
            "clientInfo": {"name": "contextcon-entry", "version": "1.0"}})
        self._rpc("notifications/initialized", notify=True)
        boot = self._tool("conversation_create",
                          {"title": "contextcon bootstrap"})
        if not self._datapack_id:
            name = f"contextcon-{int(time.time())}-{os.getpid()}"
            dp = self._tool("datapack_create",
                            {"name": name, "conversation_id": boot["id"]})
            self._datapack_id = dp["datapack_id"]
        conv = self._tool("conversation_create", {
            "title": "contextcon session", "datapack_id": self._datapack_id})
        self._conversation_id = conv["id"]
        self._started = True

    def _args(self, **extra) -> dict:
        self._start()
        return {"conversation_id": self._conversation_id,
                "datapack_id": self._datapack_id, **extra}

    # -- conversation turns -------------------------------------------------
    # Meko stores turns (input, output) pairs; the interface above it
    # appends single messages. Messages are buffered and paired in
    # order; a trace recorded for a question rides on its turn as
    # reasoning + metadata — Meko's own decision-trace fields.

    def conversation_add(self, role: str, text: str) -> None:
        self._conv_buffer.append((role, text))

    def trace_record(self, trace: Trace) -> None:
        self._trace_notes[trace.question] = trace
        self._flush_conversation()

    def _send_turn(self, inp: str, outp: str) -> None:
        args = self._args(input=inp, output=outp)
        note = self._trace_notes.pop(inp, None)
        if note is not None:
            args["reasoning"] = note.reasoning
            args["metadata"] = json.dumps(
                {"tool_calls": note.tool_calls, "tokens": note.tokens})
        self._tool("conversation_add_message", args)

    def _flush_conversation(self) -> None:
        if not self._conv_buffer:
            return
        self._start()
        buf, self._conv_buffer = self._conv_buffer, []
        i = 0
        while i < len(buf):
            role, text = buf[i]
            if (role == "user" and i + 1 < len(buf)
                    and buf[i + 1][0] == "assistant"):
                self._send_turn(text, buf[i + 1][1])
                i += 2
            elif role == "user":
                self._send_turn(text, "")
                i += 1
            else:
                self._send_turn("", text)
                i += 1

    def flush(self) -> None:
        """Push any buffered conversation messages to Meko now."""
        self._flush_conversation()

    # -- memory ---------------------------------------------------------------

    def memory_add(self, text: str, *, shared: bool = False) -> str:
        self._flush_conversation()
        out = self._tool("memory_add", self._args(text=text))
        ref = str(out["results"][0]["id"])
        if shared:
            self.memory_promote(ref)
        return ref

    def memory_search(self, query: str, limit: int = 5) -> list[SearchHit]:
        self._flush_conversation()
        out = self._tool("memory_search",
                         self._args(query=query, limit=limit))
        return [SearchHit("memory", str(h.get("id", "")),
                          h.get("memory", ""), float(h.get("score", 0.0)))
                for h in out.get("results", [])]

    def memory_promote(self, ref: str) -> None:
        self._tool("memory_promote", self._args(memory_ids=[ref]))

    # -- knowledge --------------------------------------------------------------
    # Meko's knowledge base ingests FILES. The document is written as
    # "Title\ntext" so a returned chunk carries its title on its first
    # line, exactly the shape the rest of the entry already expects.

    def knowledge_add(self, title: str, text: str) -> str:
        self._flush_conversation()
        if self._tmpdir is None:
            self._tmpdir = tempfile.mkdtemp(prefix="meko-kb-")
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:48]
        path = os.path.join(self._tmpdir, (slug or "doc") + ".txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"{title}\n{text}")
        out = self._tool("knowledgebase_upload_file", self._args(path=path))
        self._await_indexed(title)
        return str(out.get("document_key") or out.get("document_id") or path)

    def _await_indexed(self, title: str, timeout: float = 180.0) -> None:
        """Seeding is only real once the document is retrievable."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            out = self._tool("knowledgebase_search",
                             self._args(query=title, limit=5))
            for h in out.get("results", []):
                if title in h.get("chunk_text", ""):
                    return
            time.sleep(2.0)
        raise TimeoutError(
            f"Meko did not index knowledge document {title!r} "
            f"within {timeout:.0f}s")

    # -- unified context search -------------------------------------------------

    def context_search(self, query: str, limit: int = 5) -> list[SearchHit]:
        self._flush_conversation()
        out = self._tool("context_search",
                         self._args(query=query, limit=limit))
        results = out.get("results", {})
        hits: list[SearchHit] = []
        for h in results.get("knowledge_base", []):
            score = h.get("rerank_score")
            if score is None:
                d = h.get("distance")
                score = (max(0.0, 1.0 - d)
                         if isinstance(d, (int, float)) else 0.0)
            hits.append(SearchHit(
                "knowledge",
                str(h.get("document_id") or h.get("id", "")),
                h.get("chunk_text", ""), float(score)))
        for h in results.get("memory", []):
            hits.append(SearchHit("memory", str(h.get("id", "")),
                                  h.get("memory", ""),
                                  float(h.get("score", 0.0))))
        conv = results.get("conversation") or {}
        for h in conv.get("hits", []):
            text = h.get("text") or "\n".join(
                x for x in (h.get("input"), h.get("output")) if x)
            hits.append(SearchHit("conversation", str(h.get("id", "")),
                                  text, float(h.get("score", 0.0) or 0.0)))
        return sorted(hits, key=lambda h: -h.score)[:limit]

    # -- artifacts ----------------------------------------------------------------

    def artifact_put(self, name: str, text: str) -> str:
        self._flush_conversation()
        filename = name if "." in name else name + ".txt"
        out = self._tool("artifact_put", self._args(
            filename=filename, content_type="text/plain",
            content_base64=base64.b64encode(text.encode()).decode()))
        return str(out["content_hash"])

    def artifact_get(self, ref: str) -> str:
        out = self._tool("artifact_get", self._args(content_hash=ref))
        return base64.b64decode(out["content_base64"]).decode()
