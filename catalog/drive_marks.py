"""Head-view drive marks: the shapes that stand for a screw drive in the head view.

Sizes follow docs/superpowers/specs/2026-12-13-head-view-drive-marks.md: a fraction of the
head diameter, the slot and cross with a floor in printed dots. Coordinates are head-view
drawing millimetres with the head centre at (0, 0) and +y up in the written image; ``dot`` is
the drawing length of one printed dot, which only the renderer knows.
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
HEX_ACROSS_CORNERS_RATIO = 0.62
LOBE_OUTER_RATIO = 0.35          # ra / D
LOBE_INNER_RATIO = 0.55          # rb / ra
LOBE_RADIUS_RATIO = 0.24         # rl / ra
_SIXTH = math.pi / 3.0
_UP = math.pi / 2.0

Point = tuple[float, float]


@dataclass(frozen=True)
class DriveMark:
    kind: str
    head_d: float


def _arc(r: float, start: float, stop: float, tolerance: float) -> list[Point]:
    """Points on the circle of radius ``r`` from angle ``start`` to ``stop`` (radians), close
    enough that no chord strays more than ``tolerance`` from the arc."""
    step = 2.0 * math.acos(max(-1.0, 1.0 - tolerance / r))
    n = max(1, math.ceil(abs(stop - start) / step))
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


def _hexagon(head_d: float, dot: float) -> tuple[Point, ...]:
    r = HEX_ACROSS_CORNERS_RATIO * head_d / 2.0
    return tuple((r * math.cos(_UP + i * _SIXTH), r * math.sin(_UP + i * _SIXTH))
                 for i in range(6))


def _arc_about(centre: Point, r: float, start: float, stop: float,
               tolerance: float) -> list[Point]:
    cx, cy = centre
    return [(cx + x, cy + y) for x, y in _arc(r, start, stop, tolerance)]


def _hexalobular(head_d: float, dot: float) -> tuple[Point, ...]:
    """Six lobes of radius rl joined by concave arcs tangent to both lobes that pass through rb
    on the valley axis; the valley-arc radius rv solves |lobe centre - valley centre| = rl + rv."""
    ra = LOBE_OUTER_RATIO * head_d
    rb, rl = LOBE_INNER_RATIO * ra, LOBE_RADIUS_RATIO * ra
    c, cos30 = ra - rl, math.cos(_SIXTH / 2.0)
    rv = (rl ** 2 - c ** 2 - rb ** 2 + 2.0 * c * rb * cos30) / (2.0 * (rb - c * cos30 - rl))
    if rv <= 0:
        raise ValueError(f"hexalobular proportions give no concave valley (rv {rv})")
    tolerance = ARC_TOLERANCE_DOTS * dot
    lobe = (0.0, c)
    valley = ((rb + rv) * math.cos(_UP - _SIXTH / 2.0), (rb + rv) * math.sin(_UP - _SIXTH / 2.0))
    to_valley = math.atan2(valley[1] - lobe[1], valley[0] - lobe[0])
    to_origin = _UP - _SIXTH / 2.0 + math.pi
    # One period counter-clockwise, from the right valley axis up to (not including) the left
    # one: half the right valley, the top lobe, and that half valley mirrored about +y.
    half_valley = _arc_about(valley, rv, to_origin, to_valley + math.pi, tolerance)
    lobe_arc = (_arc_about(lobe, rl, to_valley, _UP, tolerance)
                + _arc_about(lobe, rl, _UP, math.pi - to_valley, tolerance)[1:])
    period = half_valley[:-1] + lobe_arc[:-1] + [(-x, y) for x, y in reversed(half_valley[1:])]
    return tuple((x * math.cos(i * _SIXTH) - y * math.sin(i * _SIXTH),
                  x * math.sin(i * _SIXTH) + y * math.cos(i * _SIXTH))
                 for i in range(6) for x, y in period)


_FILLED = {"slot": _slot, "cross": _cross, "hexalobular": _hexalobular}
_OUTLINED = {"hex_socket": _hexagon}


def _check_kind(mark: DriveMark) -> None:
    if mark.kind not in _FILLED and mark.kind not in _OUTLINED:
        known = sorted({*_FILLED, *_OUTLINED})
        raise ValueError(f"unknown drive mark kind {mark.kind!r}; known: {known}")


def mark_polygons(mark: DriveMark, dot: float) -> tuple[tuple[Point, ...], ...]:
    """Closed outlines (first point not repeated) to be filled black."""
    _check_kind(mark)
    return (_FILLED[mark.kind](mark.head_d, dot),) if mark.kind in _FILLED else ()


def mark_outlines(mark: DriveMark, dot: float) -> tuple[tuple[Point, ...], ...]:
    """Closed outlines (first point not repeated) to be stroked with the visible pen."""
    _check_kind(mark)
    return (_OUTLINED[mark.kind](mark.head_d, dot),) if mark.kind in _OUTLINED else ()
