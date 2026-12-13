"""Head-view drive marks: the filled shapes that stand for a screw drive in the head view.

Sizes follow docs/superpowers/specs/2026-12-13-head-view-drive-marks.md: a fraction of the
head diameter with a floor in printed dots. Coordinates are head-view drawing millimetres
with the head centre at (0, 0); ``dot`` is the drawing length of one printed dot, which only
the renderer knows.
"""
import math
from dataclasses import dataclass

SLOT_WIDTH_RATIO = 0.16
SLOT_MIN_WIDTH_DOTS = 4.5
CROSS_BAR_LENGTH_RATIO = 0.56
CROSS_BAR_WIDTH_RATIO = 0.16
CROSS_MIN_WIDTH_DOTS = 4.0
MARK_ANGLE_DEG = 45.0
ARC_TOLERANCE_DOTS = 1 / 12

Point = tuple[float, float]


@dataclass(frozen=True)
class DriveMark:
    kind: str
    head_d: float


def _arc(r: float, start: float, stop: float, tolerance: float) -> list[Point]:
    """Points on the circle of radius ``r`` from angle ``start`` to ``stop`` (radians), close
    enough that no chord strays more than ``tolerance`` from the arc."""
    step = 2.0 * math.acos(max(-1.0, 1.0 - tolerance / r))
    n = max(1, math.ceil((stop - start) / step))
    angles = [start + (stop - start) * i / n for i in range(n + 1)]
    return [(r * math.cos(t), r * math.sin(t)) for t in angles]


def _slot(head_d: float, dot: float) -> tuple[Point, ...]:
    r = head_d / 2.0
    half_w = max(SLOT_MIN_WIDTH_DOTS * dot, SLOT_WIDTH_RATIO * head_d) / 2.0
    if half_w >= r:
        raise ValueError(f"slot band {2 * half_w} is not narrower than the head {head_d}")
    spread = math.asin(half_w / r)
    tolerance = ARC_TOLERANCE_DOTS * dot
    axis = math.radians(MARK_ANGLE_DEG)
    right = _arc(r, axis - spread, axis + spread, tolerance)
    left = _arc(r, axis + math.pi - spread, axis + math.pi + spread, tolerance)
    return tuple(right + left)


def _cross(head_d: float, dot: float) -> tuple[Point, ...]:
    h = CROSS_BAR_LENGTH_RATIO * head_d / 2.0
    a = max(CROSS_MIN_WIDTH_DOTS * dot, CROSS_BAR_WIDTH_RATIO * head_d) / 2.0
    if a >= h:
        raise ValueError(f"cross bar width {2 * a} is not shorter than its length {2 * h}")
    plus = [(h, -a), (h, a), (a, a), (a, h), (-a, h), (-a, a),
            (-h, a), (-h, -a), (-a, -a), (-a, -h), (a, -h), (a, -a)]
    c, s = math.cos(math.radians(MARK_ANGLE_DEG)), math.sin(math.radians(MARK_ANGLE_DEG))
    return tuple((x * c - y * s, x * s + y * c) for x, y in plus)


_KINDS = {"slot": _slot, "cross": _cross}


def mark_polygons(mark: DriveMark, dot: float) -> tuple[tuple[Point, ...], ...]:
    """Closed outlines (first point not repeated) to be filled black."""
    if mark.kind not in _KINDS:
        raise ValueError(f"unknown drive mark kind {mark.kind!r}; known: {sorted(_KINDS)}")
    return (_KINDS[mark.kind](mark.head_d, dot),)
