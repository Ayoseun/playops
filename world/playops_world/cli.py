from __future__ import annotations
import argparse, json, sys
from .config import LayoutConfig
from .graph import load_graph, GraphError
from .world import build_world
from .validate import check_world


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="playops-world", description="Generate a world layout from a PlayOps code graph.")
    ap.add_argument("graph", help="graph JSON produced by the analyzer")
    ap.add_argument("-o", "--out", default="-", help="output world JSON (default: stdout)")
    ap.add_argument("--config", help="JSON file overriding LayoutConfig fields")
    ap.add_argument("--strict", action="store_true", help="fail on unresolved references or orphan nodes")
    ap.add_argument("--no-check", action="store_true", help="skip invariant checks")
    a = ap.parse_args(argv)
    try:
        cfg = LayoutConfig.from_dict(json.load(open(a.config))) if a.config else LayoutConfig()
        world = build_world(load_graph(a.graph, strict=a.strict), cfg)
    except (GraphError, ValueError, OSError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if not a.no_check:
        problems = check_world(world)
        for p in problems:
            print(f"invariant violated: {p.code}: {p.message}", file=sys.stderr)
        if problems:
            return 3
    for d in world.diagnostics:
        print(f"{d.level}: {d.code}: {d.message}", file=sys.stderr)
    text = json.dumps(world.to_dict(), indent=2)
    if a.out == "-":
        print(text)
    else:
        open(a.out, "w", encoding="utf-8").write(text)
        print(f"wrote {a.out}: {len(world.districts)} districts, {len(world.buildings)} buildings, {len(world.links)} links", file=sys.stderr)
    return 0
