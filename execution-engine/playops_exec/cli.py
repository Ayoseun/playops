from __future__ import annotations
import argparse, json, os, sys
from pathlib import Path
from .chain import find_anvil, RpcError
from .compile import CompileError
from .scenario import run_scenario, ScenarioError


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="playops-exec", description="Run a scenario on a real EVM and write a graph-mapped trace.")
    ap.add_argument("scenario")
    ap.add_argument("-o", "--out", default="-")
    ap.add_argument("--solc", default=os.environ.get("PLAYOPS_SOLC") or "solc")
    ap.add_argument("--anvil", default=None, help="path to anvil (or set PLAYOPS_ANVIL)")
    a = ap.parse_args(argv)
    anvil = find_anvil(a.anvil)
    if not anvil:
        print("error: anvil not found. Install Foundry (https://getfoundry.sh) or set PLAYOPS_ANVIL.", file=sys.stderr)
        return 2
    try:
        trace = run_scenario(a.scenario, a.solc, anvil)
    except (CompileError, ScenarioError, RpcError, OSError, KeyError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    text = json.dumps(trace, indent=2)
    if a.out == "-":
        print(text)
    else:
        Path(a.out).write_text(text + "\n", encoding="utf-8")
        n = sum(len(s["events"]) for s in trace["steps"])
        print(f"wrote {a.out}: {len(trace['steps'])} steps, {n} events", file=sys.stderr)
    return 0
