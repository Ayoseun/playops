"""Structural classification of graph nodes into world archetypes.

Rules use only structural properties of the code (visibility, mutability, types,
value flow). Nothing here inspects or encodes vulnerabilities.
"""
from __future__ import annotations
import math
from .config import LayoutConfig

# bands from south (street front) to north
BAND_ENTRY, BAND_GATE, BAND_CORE, BAND_BACK, BAND_BOARD, BAND_OUTSKIRTS = "entry", "gate", "core", "back", "board", "outskirts"
BAND_ORDER = (BAND_ENTRY, BAND_GATE, BAND_CORE, BAND_BACK, BAND_BOARD)


def function_archetype(n: dict) -> str:
    if n.get("kind") == "constructor":
        return "foundry"
    if n.get("visibility") in ("external", "public"):
        m = n.get("mutability")
        if m in ("view", "pure"):
            return "kiosk"
        if m == "payable":
            return "teller"
        return "storefront"
    return "back_office"


def variable_archetype(n: dict) -> str:
    if n.get("constant") or n.get("immutable"):
        return "signpost"
    t = str(n.get("var_type", ""))
    if t.startswith("mapping(") or t.endswith("]"):
        return "ledger"
    return "safe"


def band_of(n: dict) -> str:
    t = n["type"]
    if t == "function":
        if n.get("kind") != "constructor" and n.get("visibility") in ("external", "public"):
            return BAND_ENTRY
        return BAND_BACK
    return {"modifier": BAND_GATE, "state_variable": BAND_CORE, "event": BAND_BOARD,
            "external_target": BAND_OUTSKIRTS}[t]


def archetype_of(n: dict) -> str:
    return {"function": function_archetype, "state_variable": variable_archetype}.get(n["type"], lambda _: {
        "modifier": "gatehouse", "event": "bulletin_board", "external_target": "outpost"}[n["type"]])(n)


def step_stats(n: dict) -> tuple[int, int]:
    steps = n.get("steps") or []
    return len(steps), sum(1 for s in steps if len(s.get("next", [])) > 1)


def footprint(n: dict, cfg: LayoutConfig) -> tuple[float, float, float]:
    """(width, depth, height). Size scales with code size, height with branching."""
    t = n["type"]
    if t == "state_variable":
        return cfg.state_size, cfg.state_size, cfg.floor_height
    if t == "event":
        return cfg.event_size, cfg.event_size, cfg.floor_height * 0.6
    if t == "external_target":
        return cfg.outpost_size, cfg.outpost_size, cfg.floor_height
    count, branches = step_stats(n)
    floors = 1 + min(cfg.max_floors - 1, branches)
    if t == "modifier":
        return cfg.modifier_size, cfg.modifier_size, cfg.floor_height * floors
    side = min(cfg.function_max, max(cfg.function_min, cfg.function_min + 2.0 * math.sqrt(count)))
    side = round(side * 2) / 2  # 0.5 m grid keeps coordinates exact
    return side, side, cfg.floor_height * floors


def contract_archetype(function_nodes: list[dict]) -> str:
    moves_value = any(
        f.get("mutability") == "payable" or any(s.get("sends_value") for s in f.get("steps", []))
        for f in function_nodes
    )
    return "bank" if moves_value else "office"
