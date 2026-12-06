from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any


def r3(v: float) -> float:
    return round(float(v), 3)


@dataclass(frozen=True)
class Rect:
    x: float
    z: float
    w: float
    d: float

    @property
    def x1(self) -> float:
        return self.x + self.w

    @property
    def z1(self) -> float:
        return self.z + self.d

    def overlaps(self, o: "Rect", eps: float = 1e-6) -> bool:
        return self.x < o.x1 - eps and o.x < self.x1 - eps and self.z < o.z1 - eps and o.z < self.z1 - eps

    def contains(self, o: "Rect", eps: float = 1e-6) -> bool:
        return o.x >= self.x - eps and o.z >= self.z - eps and o.x1 <= self.x1 + eps and o.z1 <= self.z1 + eps

    def shifted(self, dx: float, dz: float) -> "Rect":
        return Rect(r3(self.x + dx), r3(self.z + dz), r3(self.w), r3(self.d))

    def to_dict(self) -> dict:
        return {"x": r3(self.x), "z": r3(self.z), "w": r3(self.w), "d": r3(self.d)}


@dataclass
class Street:
    id: str
    rect: Rect
    cz: float


@dataclass
class Building:
    id: str
    graph_id: str
    district: str
    archetype: str
    rect: Rect
    height: float
    street: str
    street_cz: float
    door: tuple[float, float]
    gates: list[str]
    label: str
    attrs: dict[str, Any]
    location: dict | None

    def to_dict(self) -> dict:
        return {
            "id": self.id, "graph_id": self.graph_id, "district": self.district,
            "archetype": self.archetype, "rect": self.rect.to_dict(), "height": r3(self.height),
            "facing": "south",
            "door": {"x": r3(self.door[0]), "z": r3(self.door[1]), "street": self.street, "gates": self.gates},
            "label": self.label, "attrs": self.attrs, "location": self.location,
        }


@dataclass
class District:
    id: str
    graph_id: str | None
    name: str
    archetype: str
    rect: Rect
    spine: Rect
    gate: tuple[float, float]
    streets: list[Street]
    row: int
    avenue_cz: float
    attrs: dict[str, Any] = field(default_factory=dict)

    @property
    def spine_cx(self) -> float:
        return r3(self.spine.x + self.spine.w / 2)

    def to_dict(self) -> dict:
        return {
            "id": self.id, "graph_id": self.graph_id, "name": self.name, "archetype": self.archetype,
            "rect": self.rect.to_dict(), "spine": self.spine.to_dict(),
            "gate": {"x": r3(self.gate[0]), "z": r3(self.gate[1])},
            "streets": [{"id": s.id, "rect": s.rect.to_dict(), "cz": r3(s.cz)} for s in self.streets],
            "row": self.row, "attrs": self.attrs,
        }


@dataclass
class Link:
    id: str
    kind: str
    src: str
    dst: str
    steps: list[int]
    attrs: dict[str, Any]
    path: list[tuple[float, float]]
    provenance: str = "resolved"

    def to_dict(self) -> dict:
        return {"id": self.id, "kind": self.kind, "from": self.src, "to": self.dst, "provenance": self.provenance, "steps": self.steps,
                "attrs": self.attrs, "path": [[r3(x), r3(z)] for x, z in self.path]}
