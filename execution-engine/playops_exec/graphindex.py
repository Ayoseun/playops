"""Map (file, line) positions back to code-graph IDs."""
from __future__ import annotations
from collections import defaultdict


class GraphIndex:
    def __init__(self, graph: dict):
        self.nodes = {n["id"]: n for n in graph["nodes"]}
        self.by_file: dict[str, list[dict]] = defaultdict(list)
        for n in graph["nodes"]:
            if n["type"] in ("function", "modifier") and n.get("location"):
                self.by_file[n["location"]["file"]].append(n)
        self.contracts = {n["name"]: n for n in graph["nodes"] if n["type"] == "contract"}

    def locate(self, file: str, line: int, var: str | None = None) -> tuple[str | None, int | None]:
        """Innermost function/modifier containing `line`, and the step on that line (preferring one touching `var`)."""
        best = None
        for n in self.by_file.get(file, ()):
            loc = n["location"]
            if loc["start"] <= line <= loc["end"] and (best is None or loc["end"] - loc["start"] < best["location"]["end"] - best["location"]["start"]):
                best = n
        if best is None:
            return None, None
        on_line = [s for s in best["steps"] if s.get("line") == line]
        if var:
            touching = [s for s in on_line if var in s["reads"] or var in s["writes"]]
            on_line = touching or on_line
        return best["id"], (on_line[0]["id"] if on_line else None)

    def function_id(self, contract: str, signature: str | None) -> str | None:
        if signature is None:
            return None
        for owner in [contract, *self.contracts.get(contract, {}).get("inherits", [])]:
            fid = f"fn:{owner}.{signature}"
            if fid in self.nodes:
                return fid
        return None

    def event_id(self, contract: str, name: str) -> str | None:
        for owner in [contract, *self.contracts.get(contract, {}).get("inherits", [])]:
            eid = f"event:{owner}.{name}"
            if eid in self.nodes:
                return eid
        return None

    def vars_on_line(self, file: str, line: int) -> set[str]:
        """State variables the graph says are read or written on this source line (disambiguates packed slots)."""
        fid, _ = self.locate(file, line)
        if fid is None:
            return set()
        out: set[str] = set()
        for st in self.nodes[fid]["steps"]:
            if st.get("line") == line:
                out |= set(st["reads"]) | set(st["writes"])
        return out
