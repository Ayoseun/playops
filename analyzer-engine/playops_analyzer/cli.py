from __future__ import annotations
import argparse, json, os, shutil, subprocess, sys
from pathlib import Path

from . import GRAPH_SCHEMA_VERSION
from .extract import Extractor


def solc_binary_version(solc: str | None) -> str | None:
    exe = solc or shutil.which("solc")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    for line in out.splitlines():
        if line.startswith("Version:"):
            return line.split(":", 1)[1].strip()
    return None


def build_graph(manifest: dict, manifest_dir: Path, solc: str | None = None) -> dict:
    root = (manifest_dir / manifest["root"]).resolve()
    scope = {(root / s["path"]).resolve() for s in manifest["sources"]}
    ex = Extractor(root, scope)
    if manifest["framework"] == "plain":
        for ep in manifest["entrypoints"]:
            ex.run(root / ep, solc)
    else:  # foundry / hardhat: let the build tool resolve imports and remappings (requires it to be installed)
        ex.run(root, solc)
    ex.finalize()
    nodes = sorted(ex.nodes.values(), key=lambda n: n["id"])
    edges = sorted(ex.edges.values(), key=lambda e: (e["kind"], e["from"], e["to"], e.get("step", -1), e["provenance"], e.get("via", "")))
    return {
        "schema_version": GRAPH_SCHEMA_VERSION,
        "source": manifest["name"],
        "project": {"name": manifest["name"], "framework": manifest["framework"], "revision": manifest.get("revision"),
                    "solc": {"selected": manifest["solc"]["selected"], "binary": solc_binary_version(solc)},
                    "sources": [{"path": s["path"], "sha256": s["sha256"]} for s in manifest["sources"]]},
        "nodes": nodes, "edges": edges,
        "diagnostics": sorted(ex.diagnostics, key=lambda d: (d["level"], d["code"], d["message"])),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="playops-analyze", description="Turn a project manifest into a PlayOps code graph.")
    ap.add_argument("manifest", help="manifest.json from playops-ingest")
    ap.add_argument("-o", "--out", default="-")
    ap.add_argument("--solc", default=os.environ.get("PLAYOPS_SOLC"), help="path to a solc binary (or set PLAYOPS_SOLC)")
    ap.add_argument("--strict", action="store_true", help="exit non-zero on any error diagnostic")
    a = ap.parse_args(argv)
    try:
        mp = Path(a.manifest).resolve()
        g = build_graph(json.loads(mp.read_text(encoding="utf-8")), mp.parent, a.solc)
    except Exception as e:  # compilation and I/O failures are reported, not traced
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    for d in g["diagnostics"]:
        print(f"{d['level']}: {d['code']}: {d['message']}", file=sys.stderr)
    text = json.dumps(g, indent=2)
    if a.out == "-":
        print(text)
    else:
        Path(a.out).write_text(text + "\n", encoding="utf-8")
        print(f"wrote {a.out}: {len(g['nodes'])} nodes, {len(g['edges'])} edges", file=sys.stderr)
    return 1 if a.strict and any(d["level"] == "error" for d in g["diagnostics"]) else 0
