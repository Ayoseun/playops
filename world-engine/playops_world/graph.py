"""Loading, validating and indexing a PlayOps code graph."""
from __future__ import annotations
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

SUPPORTED_MAJOR = "0"
SUPPORTED_MINOR = 2
LAYOUT_TYPES = ("contract", "state_variable", "function", "modifier", "event", "external_target")


class GraphError(ValueError):
    """The input graph is unusable."""


@dataclass(frozen=True)
class Diagnostic:
    level: str  # "warning" | "error"
    code: str
    message: str

    def to_dict(self) -> dict:
        return {"level": self.level, "code": self.code, "message": self.message}


def sort_key(node: dict) -> tuple:
    loc = node.get("location") or {}
    return (loc.get("file") or "", loc.get("start") or 0, node["id"])


class Graph:
    """Immutable, canonicalised view of a graph. Input order never affects iteration order."""

    def __init__(self, data: dict, strict: bool = False):
        self.diagnostics: list[Diagnostic] = []
        self.strict = strict
        ver = str(data.get("schema_version", ""))
        parts = ver.split(".")
        if len(parts) < 2 or parts[0] != SUPPORTED_MAJOR:
            raise GraphError(f"unsupported graph schema_version {ver!r}")
        if int(parts[1]) > SUPPORTED_MINOR:
            self._diag("warning", "newer_schema", f"graph schema {ver} is newer than supported 0.{SUPPORTED_MINOR}; unknown fields ignored")
        self.schema_version = ver
        self.source = data.get("source", "")

        self.nodes: dict[str, dict] = {}
        for n in data.get("nodes", []):
            nid = n.get("id")
            if not nid:
                raise GraphError("node without id")
            if nid in self.nodes:
                raise GraphError(f"duplicate node id {nid!r}")
            if n.get("type") not in LAYOUT_TYPES:
                self._diag("warning", "unknown_node_type", f"{nid}: type {n.get('type')!r} ignored")
                continue
            self.nodes[nid] = n

        seen, edges = set(), []
        for e in data.get("edges", []):
            e = {"provenance": "resolved", **e}
            key = (e["kind"], e["from"], e["to"], e.get("step", -1))
            if key in seen:
                continue
            seen.add(key)
            if e["from"] not in self.nodes or e["to"] not in self.nodes:
                missing = e["from"] if e["from"] not in self.nodes else e["to"]
                if e["kind"] != "contains" or e["to"] in self.nodes or e["from"] in self.nodes:
                    self._diag("error" if strict else "warning", "unresolved_edge",
                               f"{e['kind']} edge {e['from']} -> {e['to']} references unknown node {missing}")
                continue
            edges.append(e)
        edges.sort(key=lambda e: (e["kind"], e["from"], e["to"], e.get("step", -1)))
        self.edges = edges

        # nodes that belong to a contract must name an existing one
        for nid, n in list(self.nodes.items()):
            if n["type"] in ("function", "state_variable", "modifier", "event"):
                if f"contract:{n.get('contract')}" not in self.nodes:
                    self._diag("error", "orphan_node", f"{nid} belongs to unknown contract {n.get('contract')!r}; skipped")
                    del self.nodes[nid]
        if strict and any(d.level == "error" for d in self.diagnostics):
            raise GraphError("; ".join(d.message for d in self.diagnostics if d.level == "error"))

    def _diag(self, level: str, code: str, msg: str) -> None:
        self.diagnostics.append(Diagnostic(level, code, msg))

    def of_type(self, t: str, contract: str | None = None) -> list[dict]:
        out = [n for n in self.nodes.values() if n["type"] == t and (contract is None or n.get("contract") == contract)]
        return sorted(out, key=sort_key)


def load_graph(src: str | Path | dict, strict: bool = False) -> Graph:
    if isinstance(src, dict):
        return Graph(src, strict)
    with open(src, encoding="utf-8") as fh:
        return Graph(json.load(fh), strict)
