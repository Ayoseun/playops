"""Extract a normalized graph from compiled Solidity using Slither's structural API.

Slither is used for structure and semantics only. Detectors are never run, and nothing here
labels code as vulnerable.

Provenance of every edge (see schema/README.md):
  resolved   - established directly from compiler/source analysis
  inferred   - derived by a heuristic (e.g. interface call mapped to the in-repo implementer)
  unresolved - a relationship exists but its target is not known statically
"""
from __future__ import annotations
from pathlib import Path
from typing import Any

from slither import Slither
from slither.core.declarations import Function, Modifier
from slither.core.variables.state_variable import StateVariable
from slither.slithir.operations import (EventCall, HighLevelCall, InternalCall, LowLevelCall, Send, Transfer)

from . import ids


class Extractor:
    def __init__(self, root: Path, scope: set[Path] | None = None):
        self.root = root.resolve()
        self.scope = scope
        self.nodes: dict[str, dict] = {}
        self.edges: dict[tuple, dict] = {}
        self.diagnostics: list[dict] = []

    # ---- helpers -------------------------------------------------------
    def diag(self, level: str, code: str, message: str) -> None:
        d = {"level": level, "code": code, "message": message}
        if d not in self.diagnostics:
            self.diagnostics.append(d)

    def _path(self, sm) -> Path:
        return Path(sm.filename.absolute).resolve()

    def _loc(self, sm) -> dict | None:
        if sm is None or not sm.lines:
            return None
        p = self._path(sm)
        try:
            f = p.relative_to(self.root).as_posix()
        except ValueError:
            f = sm.filename.relative
        return {"file": f, "start": min(sm.lines), "end": max(sm.lines)}

    def _in_scope(self, c) -> bool:
        return self.scope is None or self._path(c.source_mapping) in self.scope

    def add_node(self, node: dict) -> None:
        old = self.nodes.get(node["id"])
        if old is None:
            self.nodes[node["id"]] = node
        elif old != node:
            self.diag("error", "conflicting_node", f"{node['id']} is declared differently in two compilation runs")

    def add_edge(self, src: str, dst: str, kind: str, provenance: str = "resolved", **extra: Any) -> None:
        e = {"from": src, "to": dst, "kind": kind, "provenance": provenance, **extra}
        self.edges[(kind, src, dst, extra.get("step", -1), provenance, extra.get("via", ""))] = e

    def ext(self, label: str, target_kind: str, provenance: str = "resolved") -> str:
        eid = ids.external_id(label)
        self.add_node({"id": eid, "type": "external_target", "name": label, "target_kind": target_kind, "provenance": provenance})
        return eid

    # ---- main entry ----------------------------------------------------
    def run(self, target: Path, solc: str | None = None) -> None:
        sl = Slither(str(target), solc=solc) if solc else Slither(str(target))
        contracts = [c for c in sl.contracts if not (c.is_interface or c.is_library) and self._in_scope(c)]
        names: dict[str, Path] = {}
        for c in contracts:
            p = self._path(c.source_mapping)
            if names.setdefault(c.name, p) != p:
                self.diag("error", "duplicate_contract_name", f"contract {c.name} is declared in more than one file; ids would collide")
        self.fn_ids = {ids.function_id(c.name, f.full_name) for c in contracts for f in c.functions_declared if not f.is_constructor_variables}
        self.var_ids = {ids.variable_id(c.name, v.name) for c in contracts for v in c.state_variables_declared}
        self.mod_ids = {ids.modifier_id(c.name, m.name) for c in contracts for m in c.modifiers_declared}
        self.event_ids = {ids.event_id(c.name, e.name) for c in contracts for e in c.events_declared}
        self.contracts = contracts
        for c in contracts:
            self._contract(c)

    def _contract(self, c) -> None:
        cid = ids.contract_id(c.name)
        self.add_node({"id": cid, "type": "contract", "name": c.name, "provenance": "resolved",
                       "inherits": [b.name for b in c.inheritance], "location": self._loc(c.source_mapping)})
        for v in c.state_variables_declared:
            vid = ids.variable_id(c.name, v.name)
            self.add_node({"id": vid, "type": "state_variable", "name": v.name, "contract": c.name, "provenance": "resolved",
                           "var_type": str(v.type), "visibility": v.visibility, "constant": v.is_constant,
                           "immutable": v.is_immutable, "location": self._loc(v.source_mapping)})
            self.add_edge(cid, vid, "contains")
        for m in c.modifiers_declared:
            mid = ids.modifier_id(c.name, m.name)
            self.add_node({"id": mid, "type": "modifier", "name": m.name, "contract": c.name, "provenance": "resolved",
                           "location": self._loc(m.source_mapping), "steps": self._steps(c, m)})
            self.add_edge(cid, mid, "contains")
        for ev in c.events_declared:
            eid = ids.event_id(c.name, ev.name)
            self.add_node({"id": eid, "type": "event", "name": ev.name, "contract": c.name, "provenance": "resolved",
                           "params": [str(p.type) for p in ev.elems]})
            self.add_edge(cid, eid, "contains")
        event_owner = {e.name: e.contract.name for e in c.events}
        for f in c.functions_declared:
            if f.is_constructor_variables:
                continue
            fid = ids.function_id(c.name, f.full_name)
            steps = self._steps(c, f)
            kind = "constructor" if f.is_constructor else "receive" if f.is_receive else "fallback" if f.is_fallback else "function"
            self.add_node({
                "id": fid, "type": "function", "name": f.name, "signature": f.full_name, "contract": c.name, "provenance": "resolved",
                "kind": kind, "visibility": f.visibility,
                "mutability": "pure" if f.pure else "view" if f.view else "payable" if f.payable else "nonpayable",
                "params": [{"name": p.name, "type": str(p.type)} for p in f.parameters],
                "returns": [str(t) for t in (f.return_type or [])],
                "modifiers": [m.name for m in f.modifiers],
                "location": self._loc(f.source_mapping), "steps": steps})
            self.add_edge(cid, fid, "contains")
            for m in f.modifiers:
                mid = ids.modifier_id(m.contract_declarer.name, m.name)
                if mid in self.mod_ids:
                    self.add_edge(fid, mid, "guarded_by")
                else:
                    self.diag("warning", "out_of_scope_modifier", f"{fid} uses {mid}, declared outside the analysis scope; edge omitted")
            for s in steps:
                st = s["id"]
                for r in s["reads"]:
                    self.add_edge(fid, r, "reads", step=st)
                for w in s["writes"]:
                    self.add_edge(fid, w, "writes", step=st)
                for ic in s["internal_calls"]:
                    if not ic.startswith("mod:"):
                        self.add_edge(fid, ic, "calls", step=st)
                for ec in s["external_calls"]:
                    self.add_edge(fid, ec["target"], "external_call", ec["provenance"], step=st, via=ec["via"], sends_value=s["sends_value"],
                                  **({k: ec[k] for k in ("interface", "signature") if k in ec}))
                for e in s["events"]:
                    eid = ids.event_id(event_owner.get(e, c.name), e)
                    if eid in self.event_ids:
                        self.add_edge(fid, eid, "emits", step=st)
                    else:
                        self.diag("warning", "out_of_scope_event", f"{fid} emits {e}, declared outside the analysis scope; edge omitted")

    # ---- control flow steps ---------------------------------------------
    def _steps(self, c, f) -> list[dict]:
        steps = []
        for n in f.nodes:
            step: dict[str, Any] = {
                "id": n.node_id, "kind": n.type.name,
                "line": min(n.source_mapping.lines) if n.source_mapping and n.source_mapping.lines else None,
                "reads": sorted({ids.variable_id(v.contract.name, v.name) for v in n.state_variables_read if ids.variable_id(v.contract.name, v.name) in self.var_ids}),
                "writes": sorted({ids.variable_id(v.contract.name, v.name) for v in n.state_variables_written if ids.variable_id(v.contract.name, v.name) in self.var_ids}),
                "internal_calls": [], "external_calls": [], "events": [], "sends_value": False,
                "checks": [x.function.name for x in n.solidity_calls if x.function.name.startswith(("require", "assert", "revert"))],
                "next": [s.node_id for s in n.sons],
            }
            for ir in n.irs:
                if isinstance(ir, EventCall):
                    step["events"].append(str(ir.name))
                elif isinstance(ir, InternalCall) and isinstance(getattr(ir, "function", None), Function):
                    self._internal(ir.function, step)
                elif isinstance(ir, HighLevelCall):
                    self._high_level(ir, step)
                elif isinstance(ir, LowLevelCall):
                    t = self.ext(str(getattr(ir.destination, "name", ir.destination)), "address", "unresolved")
                    step["external_calls"].append({"kind": "low_level", "target": t, "function": str(ir.function_name), "provenance": "unresolved", "via": "low_level"})
                    if getattr(ir, "call_value", None) is not None:
                        step["sends_value"] = True
                elif isinstance(ir, (Send, Transfer)):
                    t = self.ext(str(getattr(ir.destination, "name", ir.destination)), "address", "unresolved")
                    step["external_calls"].append({"kind": "native_transfer", "target": t, "function": type(ir).__name__.lower(), "provenance": "unresolved", "via": "native_transfer"})
                    step["sends_value"] = True
            step["internal_calls"] = sorted(set(step["internal_calls"]))
            steps.append(step)
        return steps

    def _internal(self, fn, step: dict) -> None:
        decl = fn.contract_declarer
        if isinstance(fn, Modifier):
            step["internal_calls"].append(ids.modifier_id(decl.name, fn.name))
            return
        fid = ids.function_id(decl.name, fn.full_name)
        if fid in self.fn_ids:
            step["internal_calls"].append(fid)
        else:  # inherited from a contract outside the analysis scope (e.g. a dependency)
            step["internal_calls"].append(self.ext(f"{decl.name}.{fn.name}", "out_of_scope"))

    def _high_level(self, ir, step: dict) -> None:
        callee = ir.function
        out: list[tuple[str, str, str]] = []  # (target id, provenance, via)
        iface: dict = {}
        if isinstance(callee, StateVariable):
            vid = ids.variable_id(callee.contract.name, callee.name)
            out.append((vid, "resolved", "getter") if vid in self.var_ids
                       else (self.ext(f"{callee.contract.name}.{callee.name}", "out_of_scope"), "resolved", "getter"))
        elif isinstance(callee, Function):
            decl = callee.contract_declarer
            fid = ids.function_id(decl.name, callee.full_name)
            if fid in self.fn_ids:
                out.append((fid, "resolved", "high_level"))
            elif decl.is_interface:
                # resolved in finalize(): implementers may live in another compilation run
                out.append((self.ext(f"{decl.name}.{callee.name}", "interface", "unresolved"), "unresolved", "interface"))
                iface = {"interface": decl.name, "signature": callee.full_name}
            else:
                out.append((self.ext(f"{decl.name}.{callee.name}", "library" if decl.is_library else "out_of_scope"), "resolved", "high_level"))
        else:
            out.append((self.ext(str(getattr(ir.destination, "name", ir.destination)), "unknown", "unresolved"), "unresolved", "high_level"))
        for tid, prov, via in out:
            step["external_calls"].append({"kind": "high_level", "target": tid, "function": str(getattr(ir.function_name, "value", ir.function_name)), "provenance": prov, "via": via, **(iface if via == "interface" else {})})
        if getattr(ir, "call_value", None) is not None:
            step["sends_value"] = True

    # ---- cross-run resolution ------------------------------------------
    def finalize(self) -> None:
        """Map interface calls to in-repo implementers (provenance: inferred). Needs the merged graph."""
        contracts = {n["name"]: n for n in self.nodes.values() if n["type"] == "contract"}

        def candidates(iface: str, sig: str) -> list[str]:
            found = []
            for c in contracts.values():
                if iface in c.get("inherits", []):
                    for owner in [c["name"], *c.get("inherits", [])]:
                        fid = ids.function_id(owner, sig)
                        if fid in self.nodes:
                            found.append(fid)
                            break
            return sorted(set(found))

        for key, e in list(self.edges.items()):
            if e["kind"] != "external_call" or e.get("via") != "interface" or e["provenance"] != "unresolved":
                continue
            cands = candidates(e["interface"], e["signature"])
            if not cands:
                continue
            del self.edges[key]
            for c in cands:
                self.add_edge(e["from"], c, "external_call", "inferred", step=e["step"], via="interface",
                              sends_value=e["sends_value"], interface=e["interface"], signature=e["signature"])
        for n in self.nodes.values():
            if n["type"] not in ("function", "modifier"):
                continue
            for st in n["steps"]:
                new = []
                for ec in st["external_calls"]:
                    cands = candidates(ec["interface"], ec["signature"]) if ec.get("via") == "interface" and ec["provenance"] == "unresolved" else []
                    new += [{**ec, "target": c, "provenance": "inferred"} for c in cands] or [ec]
                st["external_calls"] = new
        used = {e["to"] for e in self.edges.values()} | {s["target"] for n in self.nodes.values() if "steps" in n for st in n["steps"] for s in st["external_calls"]} | {i for n in self.nodes.values() if "steps" in n for st in n["steps"] for i in st["internal_calls"]}
        for nid in [i for i, n in self.nodes.items() if n["type"] == "external_target" and i not in used]:
            del self.nodes[nid]
