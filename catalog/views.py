"""What a family hands the renderer to draw its two views in ISO 6410-3 simplified form."""
from dataclasses import dataclass

from catalog.drive_marks import DriveMark

Point = tuple[float, float]


def side_point(z: float, x: float) -> Point:
    """Model point (z along the axis, x across it) in the side-view frame (u, v) = (-z, x)."""
    return (-z, x)


def side_segment(z1: float, x1: float, z2: float, x2: float) -> tuple[Point, Point]:
    return side_point(z1, x1), side_point(z2, x2)


@dataclass(frozen=True)
class SimplifiedViews:
    front_part: object
    side_part: object
    front_mark: DriveMark | None = None
    side_symbols: tuple = ()
