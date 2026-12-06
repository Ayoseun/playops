"""Run a scenario (deploys and calls) on Anvil and produce a graph-mapped execution trace."""
from __future__ import annotations
import json
from pathlib import Path

from eth_abi import encode as abi_encode

from . import TRACE_SCHEMA_VERSION
from .chain import Chain
from .compile import compile_sources
from .graphindex import GraphIndex
from .tracer import Deployment, Tracer
from .util import keccak256, parse_value

ACTORS = ["deployer", "alice", "bob", "mallory", "carol", "dave", "erin", "frank", "grace", "heidi"]


class ScenarioError(RuntimeError):
    pass


def _encode_args(types: list[str], args: list, resolve) -> bytes:
    vals = []
    for t, a in zip(types, args):
        if t == "address":
            vals.append(resolve(a))
        elif t.startswith(("uint", "int")):
            vals.append(parse_value(a))
        else:
            vals.append(a)
    return abi_encode(types, vals)


def run_scenario(path: str | Path, solc: str, anvil: str) -> dict:
    sp = Path(path).resolve()
    scn = json.loads(sp.read_text(encoding="utf-8"))
    mpath = (sp.parent / scn["manifest"]).resolve()
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    graph = json.loads((sp.parent / scn["graph"]).resolve().read_text(encoding="utf-8"))
    root = (mpath.parent / manifest["root"]).resolve()
    sources = {s["path"]: (root / s["path"]).read_text(encoding="utf-8") for s in manifest["sources"]}
    for extra in scn.get("extra_sources", []):  # actor contracts live outside the analyzed project
        sources[f"scenario/{Path(extra).name}"] = (sp.parent / extra).read_text(encoding="utf-8")
    build = compile_sources(sources, solc)
    gi = GraphIndex(graph)

    with Chain(anvil) as ch:
        accts = dict(zip(ACTORS, ch.accounts()))
        names: dict[str, str] = {a.lower(): n for n, a in accts.items()}
        instances: dict[str, dict] = {}
        deployments: dict[str, Deployment] = {}

        def resolve(ref: str) -> str:
            if isinstance(ref, str) and ref.startswith("@"):
                k = ref[1:]
                if k in instances:
                    return instances[k]["address"]
                if k in accts:
                    return accts[k]
                raise ScenarioError(f"unknown reference {ref}")
            return ref

        def balances() -> dict:
            out = {n: ch.balance(a) for n, a in accts.items() if n in scn.get("watch", [])}
            out.update({n: ch.balance(i["address"]) for n, i in instances.items()})
            return {k: str(v) for k, v in out.items()}

        steps = []
        for i, st in enumerate(scn["steps"]):
            sender = accts[st.get("from", "deployer")]
            rec = {"index": i, "id": st.get("id", f"step-{i}"), "do": st["do"], "from": st.get("from", "deployer")}
            if st["do"] == "deploy":
                comp = build.contracts[st["contract"]]
                ctor = next((x for x in comp.abi if x["type"] == "constructor"), {"inputs": []})
                data = comp.creation + _encode_args([x["type"] for x in ctor["inputs"]], st.get("args", []), resolve)
                rc = ch.send(sender, None, data, parse_value(st.get("value", 0)))
                if rc["status"] != "0x1":
                    raise ScenarioError(f"deploy of {st['contract']} failed")
                address = rc["contractAddress"].lower()
                instances[st["as"]] = {"address": address, "contract": comp.name}
                deployments[address] = Deployment.of(address, comp)
                names[address] = st["as"]
                rec.update(contract=comp.name, **{"as": st["as"]}, address=address, status="success", gas_used=int(rc["gasUsed"], 16), events=[])
            elif st["do"] == "call":
                inst = instances[st["to"]]
                sig = st["fn"]
                types = [t for t in sig[sig.index("(") + 1:-1].split(",") if t]
                data = keccak256(sig.encode())[:4] + _encode_args(types, st.get("args", []), resolve)
                value = parse_value(st.get("value", 0))
                rc = ch.send(sender, inst["address"], data, value)
                logs = ch.trace(rc["hash"])
                tracer = Tracer(build, gi, deployments, names)
                events = tracer.run(logs, {"to": inst["address"]})
                comp = build.contracts[inst["contract"]]
                rec.update(to=st["to"], contract=inst["contract"], fn=gi.function_id(inst["contract"], sig), signature=sig,
                           value=hex(value), status="success" if rc["status"] == "0x1" else "reverted",
                           gas_used=int(rc["gasUsed"], 16), events=events)
            else:
                raise ScenarioError(f"unknown action {st['do']!r}")
            rec["balances"] = balances()
            steps.append(rec)
        return {"schema_version": TRACE_SCHEMA_VERSION, "scenario": scn.get("name", sp.stem), "graph": graph.get("source"),
                "graph_schema_version": graph["schema_version"], "chain": {"client": "anvil"},
                "actors": accts, "instances": instances, "steps": steps}
