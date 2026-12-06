#!/usr/bin/env python3
"""PlayOps analyzer: Solidity repo -> neutral code graph (JSON).

The graph describes what the code IS and DOES. It deliberately carries no
vulnerability labels and does not run Slither's detectors.

Usage: python analyze.py <path-to-repo-or-file> [-o out.json] [--solc /path/to/solc]
"""
import argparse, json, sys
from slither import Slither
from slither.core.cfg.node import NodeType
from slither.core.declarations import Modifier
from slither.slithir.operations import (
    EventCall, HighLevelCall, LowLevelCall, Send, Transfer, LibraryCall, InternalCall,
)

SCHEMA_VERSION = "0.1"


def loc(sm):
    """Source location of a slither source mapping."""
    if sm is None or not sm.lines:
        return None
    return {"file": sm.filename.relative, "start": min(sm.lines), "end": max(sm.lines)}


def fid(f):
    return f"fn:{f.contract_declarer.name}.{f.full_name}"


def vid(v):
    return f"var:{v.contract.name}.{v.name}"


def analyze_function(f):
    steps = []
    for n in f.nodes:
        step = {
            "id": n.node_id,
            "kind": n.type.name,
            "line": min(n.source_mapping.lines) if n.source_mapping and n.source_mapping.lines else None,
            "reads": sorted({vid(v) for v in n.state_variables_read}),
            "writes": sorted({vid(v) for v in n.state_variables_written}),
            "internal_calls": [], "external_calls": [], "events": [],
            "sends_value": False,
            "checks": [c.function.name for c in n.solidity_calls if c.function.name.startswith(("require", "assert", "revert"))],
            "next": [s.node_id for s in n.sons],
        }
        for ir in n.irs:
            if isinstance(ir, EventCall):
                step["events"].append(str(ir.name))
            elif isinstance(ir, InternalCall) and getattr(ir, "function", None) is not None and hasattr(ir.function, "contract_declarer"):
                step["internal_calls"].append(
                    f"mod:{ir.function.contract_declarer.name}.{ir.function.name}" if isinstance(ir.function, Modifier) else fid(ir.function))
            elif isinstance(ir, (HighLevelCall, LibraryCall)):
                tgt = getattr(ir.destination, "name", str(ir.destination))
                step["external_calls"].append({"kind": "high_level", "target": str(tgt), "function": str(getattr(ir.function_name, "value", ir.function_name))})
                if getattr(ir, "call_value", None) is not None:
                    step["sends_value"] = True
            elif isinstance(ir, LowLevelCall):
                step["external_calls"].append({"kind": "low_level", "target": str(getattr(ir.destination, "name", ir.destination)), "function": str(ir.function_name)})
                if getattr(ir, "call_value", None) is not None:
                    step["sends_value"] = True
            elif isinstance(ir, (Send, Transfer)):
                step["external_calls"].append({"kind": "native_transfer", "target": str(getattr(ir.destination, "name", ir.destination)), "function": type(ir).__name__.lower()})
                step["sends_value"] = True
        steps.append(step)
    return steps


def build(path, solc):
    sl = Slither(path, solc=solc) if solc else Slither(path)
    nodes, edges = [], []

    def add_edge(src, dst, kind, **extra):
        e = {"from": src, "to": dst, "kind": kind}
        e.update(extra)
        if e not in edges:
            edges.append(e)

    for c in sl.contracts_derived:
        if c.is_interface or c.is_library:
            continue
        cid = f"contract:{c.name}"
        nodes.append({"id": cid, "type": "contract", "name": c.name, "location": loc(c.source_mapping),
                      "inherits": [b.name for b in c.inheritance]})

        for v in c.state_variables_declared:
            nodes.append({"id": vid(v), "type": "state_variable", "name": v.name, "contract": c.name,
                          "var_type": str(v.type), "visibility": v.visibility, "constant": v.is_constant,
                          "immutable": v.is_immutable, "location": loc(v.source_mapping)})
            add_edge(cid, vid(v), "contains")

        for m in c.modifiers_declared:
            nodes.append({"id": f"mod:{c.name}.{m.name}", "type": "modifier", "name": m.name, "contract": c.name,
                          "location": loc(m.source_mapping), "steps": analyze_function(m)})
            add_edge(cid, f"mod:{c.name}.{m.name}", "contains")

        for ev in c.events_declared:
            nodes.append({"id": f"event:{c.name}.{ev.name}", "type": "event", "name": ev.name, "contract": c.name,
                          "params": [str(p.type) for p in ev.elems]})
            add_edge(cid, f"event:{c.name}.{ev.name}", "contains")

        for f in c.functions_declared:
            if f.is_constructor_variables:
                continue
            steps = analyze_function(f)
            event_owner = {ev.name: ev.contract.name for ev in c.events}
            nodes.append({
                "id": fid(f), "type": "function", "name": f.name, "signature": f.full_name, "contract": c.name,
                "kind": "constructor" if f.is_constructor else "function",
                "visibility": f.visibility, "mutability": "pure" if f.pure else "view" if f.view else "payable" if f.payable else "nonpayable",
                "params": [{"name": p.name, "type": str(p.type)} for p in f.parameters],
                "returns": [str(t) for t in (f.return_type or [])],
                "modifiers": [m.name for m in f.modifiers],
                "location": loc(f.source_mapping), "steps": steps,
            })
            add_edge(cid, fid(f), "contains")
            for m in f.modifiers:
                add_edge(fid(f), f"mod:{m.contract_declarer.name}.{m.name}", "guarded_by")
            for s in steps:
                for r in s["reads"]:
                    add_edge(fid(f), r, "reads", step=s["id"])
                for w in s["writes"]:
                    add_edge(fid(f), w, "writes", step=s["id"])
                for ic in s["internal_calls"]:
                    if not ic.startswith("mod:"):  # modifiers are expressed via guarded_by
                        add_edge(fid(f), ic, "calls", step=s["id"])
                for ec in s["external_calls"]:
                    add_edge(fid(f), f"ext:{ec['target']}", "external_call", step=s["id"], via=ec["kind"], function=ec["function"], sends_value=s["sends_value"])
                for e in s["events"]:
                    add_edge(fid(f), f"event:{event_owner.get(e, c.name)}.{e}", "emits", step=s["id"])

    ext = sorted({e["to"] for e in edges if e["to"].startswith("ext:")})
    for x in ext:
        nodes.append({"id": x, "type": "external_target", "name": x[4:]})
    return {"schema_version": SCHEMA_VERSION, "source": str(path), "nodes": nodes, "edges": edges}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("-o", "--out", default="-")
    ap.add_argument("--solc", default=None)
    a = ap.parse_args()
    g = build(a.path, a.solc)
    out = json.dumps(g, indent=2)
    if a.out == "-":
        print(out)
    else:
        open(a.out, "w").write(out)
        print(f"wrote {a.out}: {len(g['nodes'])} nodes, {len(g['edges'])} edges", file=sys.stderr)
