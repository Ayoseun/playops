from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .manifest import build_manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="playops-ingest", description="Discover a Solidity project and write its manifest.")
    ap.add_argument("path", help="a project directory or a single .sol file")
    ap.add_argument("-o", "--out", default="-", help="manifest JSON path (default: stdout)")
    ap.add_argument("--include-tests", action="store_true", help="include test/script/mock directories")
    a = ap.parse_args(argv)
    try:
        m = build_manifest(a.path, a.include_tests, relative_to=(Path(a.out).resolve().parent if a.out != "-" else None))
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    for d in m["diagnostics"]:
        print(f"{d['level']}: {d['code']}: {d['message']}", file=sys.stderr)
    text = json.dumps(m, indent=2, sort_keys=False)
    if a.out == "-":
        print(text)
    else:
        Path(a.out).write_text(text + "\n", encoding="utf-8")
        print(f"wrote {a.out}: {m['framework']} project, {len(m['sources'])} sources, {len(m['entrypoints'])} entrypoints, solc {m['solc']['selected']}", file=sys.stderr)
    return 1 if any(d["level"] == "error" for d in m["diagnostics"]) else 0
