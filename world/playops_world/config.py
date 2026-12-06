from __future__ import annotations
from dataclasses import dataclass, asdict, fields


@dataclass(frozen=True)
class LayoutConfig:
    """All tunables for layout. Units are metres. Changing any value changes the output."""
    street_w: float = 6.0
    spine_w: float = 8.0
    lot_gap: float = 4.0
    row_gap: float = 2.0
    band_gap: float = 10.0
    district_pad: float = 8.0
    district_gap: float = 30.0
    avenue_w: float = 14.0
    avenue_margin: float = 6.0
    trunk_w: float = 14.0
    function_min: float = 10.0
    function_max: float = 26.0
    state_size: float = 8.0
    modifier_size: float = 10.0
    event_size: float = 6.0
    outpost_size: float = 10.0
    floor_height: float = 3.5
    max_floors: int = 6
    district_aspect: float = 1.6
    world_aspect: float = 1.3
    min_district_width: float = 60.0
    sweeps: int = 4

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "LayoutConfig":
        known = {f.name for f in fields(cls)}
        unknown = set(d) - known
        if unknown:
            raise ValueError(f"unknown config keys: {sorted(unknown)}")
        return cls(**d)
