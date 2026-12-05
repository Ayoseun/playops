"""Layout of one district in local coordinates (origin = south-west corner)."""
from __future__ import annotations
import math
from dataclasses import dataclass
from .config import LayoutConfig
from .archetypes import BAND_ORDER
from .model import Rect, r3


@dataclass
class Lot:
    node_id: str
    w: float
    d: float
    band: str
    line: int
    x: float = 0.0
    z: float = 0.0
    street_index: int = 0


@dataclass
class LocalLayout:
    lots: list[Lot]
    street_rects: list[Rect]
    street_cz: list[float]
    spine: Rect
    width: float
    depth: float


def order_bands(bands: dict[str, list[Lot]], adj: dict[str, set[str]], sweeps: int) -> None:
    """Barycenter crossing reduction. Stable: ties keep source order, so unrelated edits don't reshuffle."""
    band_of = {l.node_id: b for b, ls in bands.items() for l in ls}
    for ls in bands.values():
        ls.sort(key=lambda l: (l.line, l.node_id))
    sweep_order = ("gate", "core", "board", "back", "entry")
    for _ in range(sweeps):
        for b in sweep_order:
            ls = bands.get(b, [])
            if len(ls) < 2:
                continue
            rank: dict[str, float] = {}
            for bb, lls in bands.items():
                n = len(lls)
                for i, l in enumerate(lls):
                    rank[l.node_id] = i / (n - 1) if n > 1 else 0.5
            def bary(item: tuple[int, Lot]) -> tuple:
                i, l = item
                nb = [rank[o] for o in adj.get(l.node_id, ()) if band_of.get(o) not in (None, b)]
                return (sum(nb) / len(nb) if nb else rank[l.node_id], i)
            bands[b] = [l for _, l in sorted(enumerate(ls), key=bary)]


def layout_district(bands: dict[str, list[Lot]], adj: dict[str, set[str]], cfg: LayoutConfig,
                    band_order: tuple[str, ...] = BAND_ORDER) -> LocalLayout:
    order_bands(bands, adj, cfg.sweeps)
    all_lots = [l for b in band_order for l in bands.get(b, [])]
    area = sum((l.w + cfg.lot_gap) * (l.d + cfg.lot_gap) for l in all_lots)
    widest = max((l.w for l in all_lots), default=0.0)
    content_w = max(widest, math.ceil(math.sqrt(area) * cfg.district_aspect),
                    cfg.min_district_width - cfg.spine_w - 2 * cfg.lot_gap)
    x0 = cfg.spine_w + cfg.lot_gap

    street_rects: list[Rect] = []
    street_cz: list[float] = []
    cursor = 0.0
    for bi, b in enumerate(band_order):
        lots = bands.get(b, [])
        if not lots:
            continue
        rows: list[list[Lot]] = [[]]
        used = 0.0
        for l in lots:
            need = l.w if not rows[-1] else l.w + cfg.lot_gap
            if rows[-1] and used + need > content_w:
                rows.append([])
                used = 0.0
                need = l.w
            used += need
            rows[-1].append(l)
        for ri, row in enumerate(rows):
            sidx = len(street_rects)
            street_rects.append(Rect(0, r3(cursor), 0, cfg.street_w))  # width fixed below
            street_cz.append(r3(cursor + cfg.street_w / 2))
            lz = cursor + cfg.street_w
            x = x0
            for l in row:
                l.x, l.z, l.street_index = r3(x), r3(lz), sidx
                x += l.w + cfg.lot_gap
            depth = max(l.d for l in row)
            last_row_of_band = ri == len(rows) - 1
            cursor = lz + depth + (cfg.band_gap if last_row_of_band else cfg.row_gap)
    width = x0 + content_w + cfg.district_pad
    depth_total = max(cursor, cfg.street_w) + cfg.district_pad - (cfg.band_gap if all_lots else 0)
    depth_total = max(depth_total, cfg.street_w + cfg.district_pad)
    street_rects = [Rect(0, s.z, r3(width), s.d) for s in street_rects]
    return LocalLayout(all_lots, street_rects, street_cz, Rect(0, 0, cfg.spine_w, r3(depth_total)), r3(width), r3(depth_total))
