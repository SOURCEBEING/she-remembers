"""Ledger access — ONE clean interface, anchors only.

The entry never carries the ledger engine. What crosses this interface is
*anchors*: a hash, a title, a byte count — the small public face of an
entry. Verification and replay are demonstrated through these calls; how
entries are packed and carried is the engine's own business and is not in
this repository.

Two backends implement the interface:

LocalDemoLedger — a plain, generic hash-chain (SHA-256 linked entries —
a textbook structure) used ONLY so the proofs and harness can run and be
tested offline. A stand-in, labelled as such wherever used.

HouseLedgerClient — the real house ledger service, loaded by path from
outside this tree (env HOUSE_LEDGER_DIR; the engine itself never enters
the repo). It runs against a fresh contest chain born for this entry,
in plain or encrypted mode (env HOUSE_LEDGER_MODE). In encrypted mode
entries are sealed (AES-256-GCM) and the chain links over the
ciphertext: verify, tamper-detection and replay all run without opening
a single entry. Only anchors cross back.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import pathlib
from abc import ABC, abstractmethod
from dataclasses import dataclass


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass
class Anchor:
    index: int
    title: str
    entry_hash: str      # hash of this entry, chained to the previous
    payload_bytes: int   # size of the full entry this anchor stands for


class LedgerClient(ABC):
    """The whole ledger surface this entry uses."""

    @abstractmethod
    def append(self, title: str, payload: str) -> Anchor:
        """Append an entry; return its anchor."""

    @abstractmethod
    def anchors(self) -> list[Anchor]:
        """All anchors, in order — the light-weight face of the chain."""

    @abstractmethod
    def fetch(self, index: int) -> str:
        """Fetch one full entry by index (the 'reappear' call)."""

    @abstractmethod
    def verify(self) -> tuple[bool, int | None]:
        """Verify the whole chain. Returns (ok, first_bad_index or None)."""

    @abstractmethod
    def state(self) -> dict:
        """Current state derived from the entries."""

    @abstractmethod
    def replay(self) -> dict:
        """Rebuild state from scratch by replaying every entry in order."""


class LocalDemoLedger(LedgerClient):
    """Generic in-memory hash chain. A stand-in for tests and offline
    proof runs — NOT the engine, and labelled as such wherever used."""

    GENESIS = "0" * 64

    def __init__(self) -> None:
        self._entries: list[dict] = []   # {title, payload, prev, hash}

    def _entry_hash(self, title: str, payload: str, prev: str) -> str:
        return _sha(json.dumps(
            {"title": title, "payload": payload, "prev": prev},
            sort_keys=True, ensure_ascii=False))

    def append(self, title: str, payload: str) -> Anchor:
        prev = self._entries[-1]["hash"] if self._entries else self.GENESIS
        h = self._entry_hash(title, payload, prev)
        self._entries.append({"title": title, "payload": payload,
                              "prev": prev, "hash": h})
        return Anchor(len(self._entries) - 1, title, h, len(payload.encode()))

    def anchors(self) -> list[Anchor]:
        return [Anchor(i, e["title"], e["hash"], len(e["payload"].encode()))
                for i, e in enumerate(self._entries)]

    def fetch(self, index: int) -> str:
        return self._entries[index]["payload"]

    def verify(self) -> tuple[bool, int | None]:
        prev = self.GENESIS
        for i, e in enumerate(self._entries):
            if e["prev"] != prev:
                return False, i
            if self._entry_hash(e["title"], e["payload"], e["prev"]) != e["hash"]:
                return False, i
            prev = e["hash"]
        return True, None

    def state(self) -> dict:
        return {"entries": len(self._entries),
                "head": self._entries[-1]["hash"] if self._entries else self.GENESIS,
                "titles": [e["title"] for e in self._entries]}

    def replay(self) -> dict:
        fresh = LocalDemoLedger()
        for e in self._entries:
            fresh.append(e["title"], e["payload"])
        return fresh.state()

    # -- test/proof hooks (not part of the public interface) ----------------
    def _tamper_for_proof(self, index: int, new_payload: str) -> None:
        """Rewrite history WITHOUT re-chaining — exactly what the tamper
        proof needs to demonstrate. Only the proof scripts call this."""
        self._entries[index]["payload"] = new_payload


class HouseLedgerClient(LedgerClient):
    """The real house ledger service, behind the same interface.

    The engine lives OUTSIDE this repository and is loaded by path;
    nothing of it is copied here. Configuration (env):
      HOUSE_LEDGER_DIR   service directory (default ~/workspace/
                         contextcon/ledger-service)
      HOUSE_LEDGER_MODE  'plain' or 'encrypted' (default 'encrypted')
      HOUSE_LEDGER_CHAIN chain file (default <dir>/contest-chain.<mode>.json)
      HOUSE_LEDGER_KEY   key file, encrypted mode (default <dir>/contest-chain.key)
    The key never crosses this interface and is never printed.
    """

    def __init__(self, service_dir=None, chain_path=None, key_path=None,
                 mode: str | None = None) -> None:
        sdir = pathlib.Path(
            service_dir or os.environ.get("HOUSE_LEDGER_DIR")
            or pathlib.Path.home() / "workspace/contextcon/ledger-service")
        self.mode = (mode or os.environ.get("HOUSE_LEDGER_MODE")
                     or "encrypted").lower()
        if self.mode not in ("plain", "encrypted"):
            raise ValueError(f"HOUSE_LEDGER_MODE must be plain|encrypted, "
                             f"got {self.mode!r}")
        encrypted = self.mode == "encrypted"
        chain = pathlib.Path(
            chain_path or os.environ.get("HOUSE_LEDGER_CHAIN")
            or sdir / f"contest-chain.{self.mode}.json")
        key = pathlib.Path(
            key_path or os.environ.get("HOUSE_LEDGER_KEY")
            or sdir / "contest-chain.key")
        spec = importlib.util.spec_from_file_location(
            "house_ledger_service", sdir / "house_ledger.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self._svc = module.HouseLedger(chain, key_path=key,
                                       encrypted=encrypted)

    @classmethod
    def from_env(cls) -> "HouseLedgerClient":
        return cls()

    # -- the interface -------------------------------------------------------
    def append(self, title: str, payload: str) -> Anchor:
        a = self._svc.append(title, payload)
        return Anchor(a["index"], a["title"], a["entry_hash"],
                      a["payload_bytes"])

    def anchors(self) -> list[Anchor]:
        return [Anchor(a["index"], a["title"], a["entry_hash"],
                       a["payload_bytes"]) for a in self._svc.anchors()]

    def fetch(self, index: int) -> str:
        return self._svc.fetch(index)

    def verify(self) -> tuple[bool, int | None]:
        return self._svc.verify()

    def state(self) -> dict:
        return self._svc.state()

    def replay(self) -> dict:
        return self._svc.replay()

    # -- proof hooks -----------------------------------------------------------
    def _tamper_for_proof(self, index: int, new_payload: str) -> None:
        """Plain mode: the classic rewrite. Encrypted mode: a rewrite is
        impossible without the key, so the proof flips one ciphertext
        byte instead (see proofs/tamper_proof_enc.py)."""
        if self.mode == "encrypted":
            self._svc.tamper_flip(index)
        else:
            self._svc.tamper_rewrite(index, new_payload)

    def stored_bytes(self, index: int) -> int:
        """Bytes the entry occupies as stored (sealed size, encrypted
        mode) — a count, safe to show; the contents are not."""
        return self._svc.anchor_of(index)["stored_bytes"]
