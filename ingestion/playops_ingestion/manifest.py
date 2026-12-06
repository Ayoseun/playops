"""Build the project manifest consumed by the analyzer. Output is deterministic (no timestamps)."""
from __future__ import annotations
import os
from pathlib import Path

from . import solc as solcmod
from .detect import (detect_framework, source_dir, requested_solc, remappings, list_sources,
                     sha256, parse_source, git_revision)

MANIFEST_SCHEMA_VERSION = "0.1"


def build_manifest(path: str | Path, include_tests: bool = False, relative_to: str | Path | None = None) -> dict:
    p = Path(path).resolve()
    if not p.exists():
        raise FileNotFoundError(p)
    single = p.is_file()
    if single and p.suffix != ".sol":
        raise ValueError(f"not a Solidity file: {p}")
    root = p.parent if single else p
    framework = "plain" if single else detect_framework(root)
    diags: list[dict] = []

    if single:
        files = [p]
    else:
        sd = source_dir(root, framework)
        base = (root / sd) if sd else root
        if not base.is_dir():
            diags.append({"level": "warning", "code": "source_dir_missing", "message": f"source directory {sd!r} not found; scanning project root"})
            base = root
        files = list_sources(root, base, include_tests)
    if not files:
        diags.append({"level": "error", "code": "no_sources", "message": "no Solidity sources found"})

    rel = lambda f: f.relative_to(root).as_posix()
    by_rel = {rel(f): f for f in files}
    sources, pragmas, imported = [], [], set()
    for r, f in sorted(by_rel.items()):
        pragma, imports = parse_source(f)
        resolved, external = [], []
        for imp in imports:
            if imp.startswith("."):
                target = os.path.normpath(os.path.join(os.path.dirname(r), imp)).replace(os.sep, "/")
                (resolved if target in by_rel else external).append(target if target in by_rel else imp)
            else:
                external.append(imp)
        imported.update(resolved)
        if pragma:
            pragmas.append(pragma)
        sources.append({"path": r, "sha256": sha256(f), "pragma": pragma, "imports": sorted(resolved), "external_imports": sorted(set(external))})
    entry = sorted(s["path"] for s in sources if s["path"] not in imported) or [s["path"] for s in sources]

    chosen, d = solcmod.select(pragmas)
    diags += d
    req = requested_solc(root, framework)
    if req:
        if not solcmod.satisfies(req, pragmas):
            diags.append({"level": "warning", "code": "solc_pin_mismatch", "message": f"configured compiler {req} does not satisfy every pragma"})
        chosen = req
    out_root = os.path.relpath(root, Path(relative_to).resolve()) if relative_to else str(root)
    return {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "name": root.name,
        "root": Path(out_root).as_posix(),
        "framework": framework,
        "revision": git_revision(root),
        "solc": {"requested": req, "pragmas": sorted(set(pragmas)), "selected": chosen},
        "sources": sources,
        "entrypoints": entry,
        "remappings": remappings(root, framework) if not single else [],
        "diagnostics": diags,
    }
