"""Orthogonal routing over the street network (building door -> street -> spine -> gate -> avenue -> trunk)."""
from __future__ import annotations
from .model import Building, District, r3

Point = tuple[float, float]


def simplify(pts: list[Point]) -> list[Point]:
    dedup: list[Point] = []
    for p in pts:
        p = (r3(p[0]), r3(p[1]))
        if not dedup or dedup[-1] != p:
            dedup.append(p)
    if len(dedup) < 3:
        return dedup
    out = [dedup[0]]
    for i in range(1, len(dedup) - 1):
        a, b, c = out[-1], dedup[i], dedup[i + 1]
        if (a[0] == b[0] == c[0]) or (a[1] == b[1] == c[1]):
            continue
        out.append(b)
    out.append(dedup[-1])
    return out


def route(a: Building, b: Building, da: District, db: District, trunk_cx: float) -> list[Point]:
    ax, bx = a.door[0], b.door[0]
    if da.id == db.id:
        if a.street == b.street:
            pts = [a.door, (ax, a.street_cz), (bx, a.street_cz), b.door]
        else:
            sp = da.spine_cx
            pts = [a.door, (ax, a.street_cz), (sp, a.street_cz), (sp, b.street_cz), (bx, b.street_cz), b.door]
        return simplify(pts)
    pts: list[Point] = [a.door, (ax, a.street_cz), (da.spine_cx, a.street_cz), da.gate, (da.spine_cx, da.avenue_cz)]
    if da.row != db.row:
        pts += [(trunk_cx, da.avenue_cz), (trunk_cx, db.avenue_cz)]
    pts += [(db.spine_cx, db.avenue_cz), db.gate, (db.spine_cx, b.street_cz), (bx, b.street_cz), b.door]
    return simplify(pts)
