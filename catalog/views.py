"""What a family hands the renderer to draw its two views in ISO 6410-3 simplified form."""
from collections.abc import Callable
from dataclasses import dataclass

from catalog.drive_marks import DriveMark

Point = tuple[float, float]


def side_point(z: float, x: float) -> Point:
    """Model point (z along the axis, x across it) in the side-view frame (u, v) = (-z, x)."""
    return (-z, x)


def side_segment(z1: float, x1: float, z2: float, x2: float) -> tuple[Point, Point]:
    return side_point(z1, x1), side_point(z2, x2)


def socket_pocket(half_width: float, z_floor: float,
                  surface_z: Callable[[float], float]) -> tuple[tuple[Point, Point], ...]:
    """A drive socket in the side view: two flanks at ``x = +-half_width`` from the floor up to
    the head surface ``surface_z(half_width)``, and the floor line between them."""
    z_top = surface_z(half_width)
    return (side_segment(z_floor, half_width, z_top, half_width),
            side_segment(z_floor, -half_width, z_top, -half_width),
            side_segment(z_floor, -half_width, z_floor, half_width))


@dataclass(frozen=True)
class ThreadRun:
    """A threaded length in the side view: from model ``z_from`` to ``z_to`` on a section of
    outline radius ``radius``. ``max_inset`` caps the thread-line inset (drawing mm), so the line
    keeps clear of a pocket inside the outline."""
    z_from: float
    z_to: float
    radius: float
    max_inset: float | None = None


@dataclass(frozen=True)
class SimplifiedViews:
    front_part: object
    side_part: object
    front_mark: DriveMark | None = None
    side_symbols: tuple = ()
    side_threads: tuple = ()
