import math

import pytest

from catalog.drive_marks import DriveMark, mark_polygons

DOT = 0.1                   # drawing millimetres per printed dot (synthetic)
LARGE_D = 400 * DOT         # 0.16 D = 64 dots: far above every floor
SMALL_D = 20 * DOT          # 0.16 D = 3.2 dots: below every floor
_DIAG = (1 / math.sqrt(2), 1 / math.sqrt(2))       # +45 degrees, rising to the right
_ANTI = (-1 / math.sqrt(2), 1 / math.sqrt(2))      # +135 degrees
_EPS = 1e-9


def _dot(p, u):
    return p[0] * u[0] + p[1] * u[1]


def _only(polygons):
    assert len(polygons) == 1
    return polygons[0]


def _slot(head_d):
    return _only(mark_polygons(DriveMark("slot", head_d), DOT))


def _cross(head_d):
    return _only(mark_polygons(DriveMark("cross", head_d), DOT))


def _rotate(p, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


def test_slot_band_on_a_large_head_is_0_16_d_wide():
    pts = _slot(LARGE_D)
    width = max(_dot(p, _ANTI) for p in pts) - min(_dot(p, _ANTI) for p in pts)
    assert width == pytest.approx(0.16 * LARGE_D)


def test_slot_band_on_a_small_head_keeps_the_4_5_dot_floor():
    pts = _slot(SMALL_D)
    width = max(_dot(p, _ANTI) for p in pts) - min(_dot(p, _ANTI) for p in pts)
    assert width == pytest.approx(4.5 * DOT)


@pytest.mark.parametrize("head_d", [LARGE_D, SMALL_D], ids=["large", "small"])
def test_slot_never_leaves_the_head_circle(head_d):
    r = head_d / 2
    assert all(math.hypot(*p) <= r + _EPS for p in _slot(head_d))


@pytest.mark.parametrize("head_d", [LARGE_D, SMALL_D], ids=["large", "small"])
def test_slot_band_reaches_the_circle_at_both_ends(head_d):
    r = head_d / 2
    pts = _slot(head_d)
    on_circle = [p for p in pts if math.hypot(*p) == pytest.approx(r, abs=_EPS)]
    assert any(_dot(p, _DIAG) > 0 for p in on_circle)
    assert any(_dot(p, _DIAG) < 0 for p in on_circle)
    assert max(_dot(p, _DIAG) for p in pts) >= r - DOT / 12
    assert min(_dot(p, _DIAG) for p in pts) <= -(r - DOT / 12)


def test_slot_ends_follow_the_circle_within_a_twelfth_of_a_dot():
    r = LARGE_D / 2
    pts = _slot(LARGE_D)
    ring = pts + pts[:1]
    for a, b in zip(ring, ring[1:]):
        on_arc = (math.hypot(*a) == pytest.approx(r, abs=_EPS)
                  and math.hypot(*b) == pytest.approx(r, abs=_EPS))
        if on_arc and math.dist(a, b) < r:          # an arc chord, not a long side of the band
            sagitta = r - math.hypot((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            assert sagitta <= DOT / 12


def test_slot_axis_rises_at_45_degrees():
    r = LARGE_D / 2
    pts = _slot(LARGE_D)
    assert max(_dot(p, _DIAG) for p in pts) == pytest.approx(r, abs=DOT / 12)
    assert max(_dot(p, _ANTI) for p in pts) == pytest.approx(0.08 * LARGE_D)


def test_cross_bars_on_a_large_head_are_0_56_d_long_and_0_16_d_wide():
    pts = _cross(LARGE_D)
    along = [_dot(p, _DIAG) for p in pts]
    assert max(along) - min(along) == pytest.approx(0.56 * LARGE_D)
    across = [_dot(p, _ANTI) for p in pts if abs(_dot(p, _DIAG)) > 0.16 * LARGE_D]
    assert max(across) - min(across) == pytest.approx(0.16 * LARGE_D)


def test_cross_bars_on_a_small_head_keep_the_4_dot_floor():
    pts = _cross(SMALL_D)
    along = [_dot(p, _DIAG) for p in pts]
    assert max(along) - min(along) == pytest.approx(0.56 * SMALL_D)
    across = [_dot(p, _ANTI) for p in pts if _dot(p, _DIAG) > 2.0 * DOT + _EPS]
    assert max(across) - min(across) == pytest.approx(4.0 * DOT)


def test_cross_is_a_12_point_outline():
    assert len(_cross(LARGE_D)) == 12


def test_cross_is_symmetric_under_a_quarter_turn():
    pts = _cross(LARGE_D)
    turned = [_rotate(p, 90.0) for p in pts]
    assert all(any(math.dist(t, p) < _EPS for p in pts) for t in turned)


def test_cross_arms_lie_on_the_diagonals():
    half = 0.28 * LARGE_D
    pts = _cross(LARGE_D)
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        tip_centre = (sx * half / math.sqrt(2), sy * half / math.sqrt(2))
        near = [p for p in pts if math.dist(p, tip_centre) <= 0.08 * LARGE_D + _EPS]
        assert len(near) == 2


@pytest.mark.parametrize("head_d", [LARGE_D, SMALL_D], ids=["large", "small"])
def test_cross_never_leaves_the_head_circle(head_d):
    assert all(math.hypot(*p) <= head_d / 2 for p in _cross(head_d))


def test_unknown_kind_is_rejected():
    with pytest.raises(ValueError):
        mark_polygons(DriveMark("hex", LARGE_D), DOT)


def test_slot_band_as_wide_as_the_head_is_rejected():
    with pytest.raises(ValueError):
        mark_polygons(DriveMark("slot", 4.5 * DOT), DOT)


def test_cross_bar_not_longer_than_it_is_wide_is_rejected():
    with pytest.raises(ValueError):
        mark_polygons(DriveMark("cross", 7 * DOT), DOT)
