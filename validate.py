"""Invariant checks on a generated world. Used by tests and the CLI (--check)."""
from __future__ import annotations
from collections import defaultdict
from dataclasses import dataclass
from .graph import LAYOUT_TYPES
from .model import Rect
from .world import World

CELL = 50.0


@dataclass(frozen=True)
class Problem:
    code: str
    message: str


class _Grid:
    def __init__(self) -> None:
        self.cells: dict[tuple[int, int], list[int]] = defaultdict(list)

    @staticmethod
    def _span(a: float, b: float) -> range:
        return range(int(a // CELL), int(b // CELL) + 1)

    def add(self, idx: int, r: Rect) -> None:
        for i in self._span(r.x, r.x1):
            for j in self._span(r.z, r.z1):
                self.cells[(i, j)].append(idx)

    def query(self, x0: float, z0: float, x1: float, z1: float) -> set[int]:
        out: set[int] = set()
        for i in self._span(min(x0, x1), max(x0, x1)):
            for j in self._span(min(z0, z1), max(z0, z1)):
                out.update(self.cells.get((i, j), ()))
        return out


def _seg_hits(p: tuple[float, float], q: tuple[float, float], r: Rect, eps: float = 1e-6) -> bool:
    """Does an axis-aligned segment pass through the open interior of r?"""
    if abs(p[0] - q[0]) < eps:  # vertical
        return r.x + eps < p[0] < r.x1 - eps and min(p[1], q[1]) < r.z1 - eps and max(p[1], q[1]) > r.z + eps
    if abs(p[1] - q[1]) < eps:  # horizontal
        return r.z + eps < p[1] < r.z1 - eps and min(p[0], q[0]) < r.x1 - eps and max(p[0], q[0]) > r.x + eps
    return True  # diagonal segments are never valid


def check_world(world: World) -> list[Problem]:
    P: list[Problem] = []
    g = world.graph

    # 1. coverage: every graph element is represented exactly once
    bld_ids = [b.graph_id for b in world.buildings]
    if len(bld_ids) != len(set(bld_ids)):
        P.append(Problem("duplicate_building", "a graph node has more than one building"))
    built = set(bld_ids)
    for nid, n in g.nodes.items():
        if n["type"] == "contract":
            if not any(d.graph_id == nid for d in world.districts):
                P.append(Problem("missing_district", nid))
        elif nid not in built:
            P.append(Problem("missing_building", nid))

    # 2. districts disjoint and inside bounds
    ds = world.districts
    for i in range(len(ds)):
        if world.bounds and not world.bounds.contains(ds[i].rect):
            P.append(Problem("district_out_of_bounds", ds[i].id))
        for j in range(i + 1, len(ds)):
            if ds[i].rect.overlaps(ds[j].rect):
                P.append(Problem("district_overlap", f"{ds[i].id} / {ds[j].id}"))

    # 3. buildings inside their district, not on streets/spine, not overlapping each other
    dmap = {d.id: d for d in ds}
    grid = _Grid()
    for i, b in enumerate(world.buildings):
        d = dmap[b.district]
        if not d.rect.contains(b.rect):
            P.append(Problem("building_outside_district", b.id))
        if b.rect.overlaps(d.spine):
            P.append(Problem("building_on_spine", b.id))
        for s in d.streets:
            if b.rect.overlaps(s.rect):
                P.append(Problem("building_on_street", f"{b.id} / {s.id}"))
        for j in grid.query(b.rect.x, b.rect.z, b.rect.x1, b.rect.z1):
            if world.buildings[j].rect.overlaps(b.rect):
                P.append(Problem("building_overlap", f"{b.id} / {world.buildings[j].id}"))
        grid.add(i, b.rect)
        if abs(b.door[0] - (b.rect.x + b.rect.w / 2)) > 1e-6 or abs(b.door[1] - b.rect.z) > 1e-6:
            P.append(Problem("door_not_on_south_face", b.id))

    # 4. links: orthogonal, correct endpoints, never through a building
    bmap = {b.id: b for b in world.buildings}
    for l in world.links:
        a, b = bmap.get(l.src), bmap.get(l.dst)
        if a is None or b is None:
            P.append(Problem("link_dangling", l.id))
            continue
        if not l.path or tuple(l.path[0]) != a.door or tuple(l.path[-1]) != b.door:
            P.append(Problem("link_bad_endpoints", l.id))
            continue
        for p, q in zip(l.path, l.path[1:]):
            if abs(p[0] - q[0]) > 1e-6 and abs(p[1] - q[1]) > 1e-6:
                P.append(Problem("link_not_orthogonal", l.id))
                break
            for j in grid.query(p[0], p[1], q[0], q[1]):
                if _seg_hits(p, q, world.buildings[j].rect):
                    P.append(Problem("link_through_building", f"{l.id} crosses {world.buildings[j].id}"))
                    break
    return P
