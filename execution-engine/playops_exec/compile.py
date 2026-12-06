"""Compile sources with solc (standard JSON) and keep what tracing needs: bytecode, source maps, ABI, storage layout."""
from __future__ import annotations
import json, subprocess
from dataclasses import dataclass, field
from pathlib import Path

OUTPUTS = ["abi", "evm.bytecode.object", "evm.deployedBytecode.object", "evm.deployedBytecode.sourceMap", "storageLayout"]


class CompileError(RuntimeError):
    pass


@dataclass
class Compiled:
    name: str
    file: str
    abi: list
    creation: bytes
    runtime: bytes
    srcmap: str
    storage: list      # [{label, slot, offset, type, declarer}]
    types: dict
    abi_functions: dict = field(default_factory=dict)  # selector hex -> signature
    abi_events: dict = field(default_factory=dict)     # topic0 hex -> (name, [types])


@dataclass
class Build:
    contracts: dict[str, Compiled]
    file_ids: dict[int, str]       # solc source id -> path
    sources: dict[str, bytes]      # path -> content


def _sig(item: dict) -> str:
    def t(i):
        if i["type"].startswith("tuple"):
            return "(" + ",".join(t(c) for c in i["components"]) + ")" + i["type"][5:]
        return i["type"]
    return f'{item["name"]}({",".join(t(i) for i in item.get("inputs", []))})'


def compile_sources(sources: dict[str, str], solc: str) -> Build:
    from .util import keccak256
    req = {"language": "Solidity", "sources": {p: {"content": c} for p, c in sources.items()},
           "settings": {"optimizer": {"enabled": False}, "outputSelection": {"*": {"*": OUTPUTS}}}}
    r = subprocess.run([solc, "--standard-json"], input=json.dumps(req), capture_output=True, text=True, timeout=300)
    out = json.loads(r.stdout or "{}")
    errs = [e for e in out.get("errors", []) if e.get("severity") == "error"]
    if errs or "contracts" not in out:
        raise CompileError("; ".join(e.get("formattedMessage", str(e)) for e in errs) or r.stderr)
    contracts: dict[str, Compiled] = {}
    for path, per in out["contracts"].items():
        for name, c in per.items():
            runtime = c["evm"]["deployedBytecode"]["object"]
            if not runtime:  # interfaces / abstract
                continue
            if name in contracts:
                raise CompileError(f"duplicate contract name {name}")
            layout = c.get("storageLayout", {"storage": [], "types": {}})
            comp = Compiled(name, path, c["abi"], bytes.fromhex(c["evm"]["bytecode"]["object"]), bytes.fromhex(runtime),
                            c["evm"]["deployedBytecode"]["sourceMap"],
                            [{"label": s["label"], "slot": int(s["slot"]), "offset": s["offset"], "type": s["type"],
                              "declarer": s["contract"].split(":")[-1]} for s in layout["storage"]], layout.get("types", {}))
            for item in c["abi"]:
                if item["type"] == "function":
                    comp.abi_functions[keccak256(_sig(item).encode())[:4].hex()] = _sig(item)
                elif item["type"] == "event":
                    comp.abi_events[keccak256(_sig(item).encode()).hex()] = item["name"]
            contracts[name] = comp
    ids = {s["id"]: p for p, s in out.get("sources", {}).items()}
    return Build(contracts, ids, {p: c.encode() for p, c in sources.items()})
