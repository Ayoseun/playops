"""Solidity version constraint handling (pragma solidity ...)."""
from __future__ import annotations
import re

Ver = tuple[int, int, int]
_TOKEN = re.compile(r"(\^|~|>=|<=|>|<|=)?\s*(\d+\.\d+(?:\.\d+)?)")


def parse_version(s: str) -> Ver | None:
    m = re.match(r"\s*v?(\d+)\.(\d+)(?:\.(\d+))?", s)
    return (int(m[1]), int(m[2]), int(m[3] or 0)) if m else None


def fmt(v: Ver) -> str:
    return ".".join(map(str, v))


def bounds(expr: str) -> tuple[Ver | None, Ver | None]:
    """(lower inclusive, upper exclusive) for one pragma expression. Only the first `||` alternative is used."""
    lower: Ver | None = None
    upper: Ver | None = None
    for op, ver in _TOKEN.findall(expr.split("||")[0]):
        v = parse_version(ver)
        if v is None:
            continue
        nxt = (v[0], v[1], v[2] + 1)
        lo, up = None, None
        if op in ("", "="):
            lo, up = v, nxt
        elif op in ("^", "~"):
            lo, up = v, ((0, v[1] + 1, 0) if v[0] == 0 else (v[0] + 1, 0, 0))
        elif op == ">=":
            lo = v
        elif op == ">":
            lo = nxt
        elif op == "<":
            up = v
        elif op == "<=":
            up = nxt
        if lo and (lower is None or lo > lower):
            lower = lo
        if up and (upper is None or up < upper):
            upper = up
    return lower, upper


def select(pragmas: list[str]) -> tuple[str | None, list[dict]]:
    """Choose the lowest compiler version satisfying every pragma. Returns (version, diagnostics)."""
    lower: Ver | None = None
    upper: Ver | None = None
    for p in pragmas:
        lo, up = bounds(p)
        if lo and (lower is None or lo > lower):
            lower = lo
        if up and (upper is None or up < upper):
            upper = up
    diags: list[dict] = []
    if lower is None:
        return None, [{"level": "warning", "code": "no_solc_constraint", "message": "no pragma gives a lower compiler bound"}]
    if upper is not None and lower >= upper:
        diags.append({"level": "error", "code": "solc_conflict",
                      "message": f"pragmas require >={fmt(lower)} and <{fmt(upper)}: no compiler satisfies all files"})
    return fmt(lower), diags


def satisfies(version: str, pragmas: list[str]) -> bool:
    v = parse_version(version)
    if v is None:
        return False
    for p in pragmas:
        lo, up = bounds(p)
        if (lo and v < lo) or (up and v >= up):
            return False
    return True
