"""Assemble a World (districts, buildings, streets, links) from a Graph."""
from __future__ import annotations
import math
from collections import defaultdict
from typing import Any

from .config import LayoutConfig
from .graph import Graph, Diagnostic, sort_key
from .archetypes import (BAND_OUTSKIRTS, archetype_of, band_of, footprint, contract_archetype, step_stats)
from .district import Lot, layout_district
from .model import Rect, Street, Building, District, Link, r3
from .routing import route

LINK_KINDS = ("calls", "reads", "writes", "emits", "external_call")
_RANK = {"runtime_observed": -1, "resolved": 0, "inferred": 1, "unresolved": 2}


def weakest(a: str, b: str) -> str:
    """The less certain of two provenance values."""
    return a if _RANK.get(a, 0) >= _RANK.get(b, 0) else b


class World:
    def __init__(self, cfg: LayoutConfig, graph: Graph):
        self.cfg = cfg
        self.graph = graph
        self.districts: list[District] = []
        self.buildings: list[Building] = []
        self.links: list[Link] = []
        self.avenues: list[Rect] = []
        self.trunk: Rect | None = None
        self.bounds: Rect | None = None
        self.diagnostics: list[Diagnostic] = list(graph.diagnostics)

    def to_dict(self) -> dict:
        from . import WORLD_SCHEMA_VERSION
        return {
            "schema_version": WORLD_SCHEMA_VERSION,
            "graph_schema_version": self.graph.schema_version,
            "source": self.graph.source,
            "config": self.cfg.to_dict(),
            "bounds": self.bounds.to_dict() if self.bounds else None,
            "districts": [d.to_dict() for d in self.districts],
            "avenues": [a.to_dict() for a in self.avenues],
            "trunk": self.trunk.to_dict() if self.trunk else None,
            "buildings": [b.to_dict() for b in self.buildings],
            "links": [l.to_dict() for l in self.links],
            "diagnostics": [d.to_dict() for d in self.diagnostics],
        }


def _contract_order(graph: Graph) -> list[dict]:
    contracts = graph.of_type("contract")
    by_name = {c["name"]: c for c in contracts}
    out, seen = [], set()

    def visit(c: dict, stack: tuple = ()) -> None:
        if c["id"] in seen or c["id"] in stack:
            return
        for base in c.get("inherits", []):
            if base in by_name:
                visit(by_name[base], stack + (c["id"],))
        if c["id"] not in seen:
            seen.add(c["id"])
            out.append(c)

    for c in contracts:
        visit(c)
    return out


def _label(n: dict) -> str:
    return n.get("signature") or n.get("name") or n["id"]


def _attrs(n: dict) -> dict[str, Any]:
    t = n["type"]
    if t == "function":
        count, branches = step_stats(n)
        return {"kind": n.get("kind"), "visibility": n.get("visibility"), "mutability": n.get("mutability"),
                "steps": count, "branches": branches,
                "receives_value": n.get("mutability") == "payable",
                "sends_value": any(s.get("sends_value") for s in n.get("steps", []))}
    if t == "state_variable":
        return {"var_type": n.get("var_type"), "visibility": n.get("visibility"),
                "constant": bool(n.get("constant")), "immutable": bool(n.get("immutable"))}
    if t == "modifier":
        count, branches = step_stats(n)
        return {"steps": count, "branches": branches}
    return {}


def build_world(graph: Graph, cfg: LayoutConfig | None = None) -> World:
    cfg = cfg or LayoutConfig()
    world = World(cfg, graph)
    nodes = graph.nodes

    guarded: dict[str, set[str]] = defaultdict(set)
    for e in graph.edges:
        if e["kind"] == "guarded_by":
            guarded[e["from"]].add(e["to"])

    # ---- adjacency used for ordering (same-contract structural relations) ----
    adj: dict[str, set[str]] = defaultdict(set)
    for e in graph.edges:
        if e["kind"] in ("reads", "writes", "guarded_by", "emits", "calls"):
            a, b = nodes[e["from"]], nodes[e["to"]]
            if a.get("contract") == b.get("contract"):
                adj[e["from"]].add(e["to"])
                adj[e["to"]].add(e["from"])

    # ---- lay out each district locally ----
    local: list[tuple[str | None, str, str, Any, dict]] = []  # (graph_id, name, archetype, layout, attrs)
    for c in _contract_order(graph):
        members = [n for t in ("function", "state_variable", "modifier", "event") for n in graph.of_type(t, c["name"])]
        bands: dict[str, list[Lot]] = defaultdict(list)
        for n in members:
            w, d, _ = footprint(n, world.cfg)
            loc = n.get("location") or {}
            bands[band_of(n)].append(Lot(n["id"], w, d, band_of(n), loc.get("start") or 0))
        fns = [n for n in members if n["type"] == "function"]
        lay = layout_district(bands, adj, cfg)
        local.append((c["id"], c["name"], contract_archetype(fns), lay,
                      {"functions": len(fns), "inherits": c.get("inherits", [])}))
    outposts = graph.of_type("external_target")
    if outposts:
        lots = [Lot(n["id"], *footprint(n, cfg)[:2], BAND_OUTSKIRTS, 0) for n in outposts]
        lay = layout_district({BAND_OUTSKIRTS: lots}, {}, cfg, band_order=(BAND_OUTSKIRTS,))
        local.insert(0, (None, "outskirts", "outskirts", lay, {}))

    # ---- pack districts into rows (outskirts alone on the southern row) ----
    rows: list[list[int]] = []
    start = 0
    if outposts:
        rows.append([0])
        start = 1
    rest = list(range(start, len(local)))
    total_area = sum((local[i][3].width + cfg.district_gap) * (local[i][3].depth + cfg.district_gap) for i in rest)
    widest = max((local[i][3].width for i in rest), default=0.0)
    max_w = max(widest, math.ceil(math.sqrt(total_area) * cfg.world_aspect)) if rest else 0.0
    cur: list[int] = []
    used = 0.0
    for i in rest:
        w = local[i][3].width
        need = w if not cur else w + cfg.district_gap
        if cur and used + need > max_w:
            rows.append(cur)
            cur, used, need = [], 0.0, w
        used += need
        cur.append(i)
    if cur:
        rows.append(cur)

    # ---- place districts, create buildings ----
    placed: dict[int, tuple[float, float, int]] = {}
    z0 = 0.0
    row_z0: list[float] = []
    world_right = 0.0
    for ri, row in enumerate(rows):
        x = 0.0
        height = 0.0
        for i in row:
            lay = local[i][3]
            placed[i] = (r3(x), r3(z0), ri)
            x += lay.width + cfg.district_gap
            height = max(height, lay.depth)
            world_right = max(world_right, x - cfg.district_gap)
        row_z0.append(r3(z0))
        z0 = z0 + height + cfg.avenue_w + cfg.avenue_margin
    top = max((placed[i][1] + local[i][3].depth for i in placed), default=0.0)
    trunk_cx = r3(-cfg.trunk_w / 2)
    world.trunk = Rect(r3(-cfg.trunk_w), r3(-cfg.avenue_w), cfg.trunk_w, r3(top + cfg.avenue_w))
    for rz in row_z0:
        world.avenues.append(Rect(r3(-cfg.trunk_w), r3(rz - cfg.avenue_w), r3(world_right + cfg.trunk_w), cfg.avenue_w))
    world.bounds = Rect(r3(-cfg.trunk_w), r3(-cfg.avenue_w), r3(world_right + cfg.trunk_w), r3(top + cfg.avenue_w))

    by_district: dict[str, District] = {}
    by_graph: dict[str, Building] = {}
    node_district: dict[str, District] = {}
    for i, (gid, name, arche, lay, attrs) in enumerate(local):
        dx, dz, ri = placed[i]
        did = f"dist:{gid}" if gid else "dist:outskirts"
        streets = [Street(f"{did}/street/{k}", rc.shifted(dx, dz), r3(cz + dz)) for k, (rc, cz) in enumerate(zip(lay.street_rects, lay.street_cz))]
        spine = lay.spine.shifted(dx, dz)
        dist = District(did, gid, name, arche, Rect(dx, dz, lay.width, lay.depth), spine,
                        (r3(spine.x + spine.w / 2), r3(dz)), streets, ri, r3(dz - cfg.avenue_w / 2), attrs)
        world.districts.append(dist)
        by_district[did] = dist
        for lot in lay.lots:
            n = nodes[lot.node_id]
            st = streets[lot.street_index]
            rect = Rect(r3(lot.x + dx), r3(lot.z + dz), lot.w, lot.d)
            gates = _gates(n, guarded.get(n["id"], ()))
            b = Building(f"bld:{n['id']}", n["id"], did, archetype_of(n), rect, footprint(n, cfg)[2], st.id, st.cz,
                         (r3(rect.x + rect.w / 2), r3(rect.z)), gates, _label(n), _attrs(n), n.get("location"))
            world.buildings.append(b)
            by_graph[n["id"]] = b
            node_district[n["id"]] = dist

    # ---- links ----
    agg: dict[tuple[str, str, str], dict[str, Any]] = {}
    for e in graph.edges:
        if e["kind"] not in LINK_KINDS:
            continue
        key = (e["kind"], e["from"], e["to"])
        a = agg.setdefault(key, {"steps": set(), "via": set(), "sends_value": False, "prov": "resolved"})
        a["prov"] = weakest(a["prov"], e.get("provenance", "resolved"))
        if "step" in e:
            a["steps"].add(e["step"])
        if e.get("via"):
            a["via"].add(e["via"])
        a["sends_value"] = a["sends_value"] or bool(e.get("sends_value"))
    for (kind, src, dst), a in sorted(agg.items()):
        if src == dst:
            continue
        if src not in by_graph or dst not in by_graph:
            world.diagnostics.append(Diagnostic("warning", "unmapped_endpoint", f"{kind} {src} -> {dst}: endpoint has no building"))
            continue
        ba, bb = by_graph[src], by_graph[dst]
        attrs: dict[str, Any] = {}
        if kind == "external_call":
            attrs = {"via": sorted(a["via"]), "sends_value": a["sends_value"]}
        path = route(ba, bb, by_district[ba.district], by_district[bb.district], trunk_cx)
        world.links.append(Link(f"link:{kind}:{src}>{dst}", kind, ba.id, bb.id, sorted(a["steps"]), attrs, path, a["prov"]))
    return world


def _gates(n: dict, guarded) -> list[str]:
    """Modifier ids guarding a function, in the function's declared modifier order."""
    if n["type"] != "function":
        return []
    ordered: list[str] = []
    for name in n.get("modifiers", []):
        for mid in sorted(guarded):
            if mid.endswith("." + name) and mid not in ordered:
                ordered.append(mid)
                break
    ordered += [m for m in sorted(guarded) if m not in ordered]
    return ordered
