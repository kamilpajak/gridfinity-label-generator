import math

import pytest
from build123d import Box, Pos

from catalog.models.set_screw import set_screw

# Synthetic fixtures (NOT real standards): body dia 12 x 30 long, hex socket across-flats 6 x
# 4.5 deep in the top (z=30) end; point at the bottom (z=0) end. Body z in [0, 30].
BASE = dict(d=12.0, length=30.0, socket_af=6.0, socket_depth=4.5)
FLAT = {**BASE, "point": "flat"}
CONE = {**BASE, "point": "cone", "point_h": 5.0, "point_d": 3.0}
DOG = {**BASE, "point": "dog", "point_h": 4.0, "point_d": 8.0}
CUP = {**BASE, "point": "cup", "point_h": 3.0, "point_d": 8.0}


def _solid_at(part, x, y, z, probe=0.5):
    """True if the part has material in a small cube centered at (x, y, z).

    build123d ``intersect`` returns None on empty overlap (do NOT use Box(mode=INTERSECT)
    inside a BuildPart — it raises on empty overlap)."""
    return part.intersect(Pos(x, y, z) * Box(probe, probe, probe)) is not None


def test_envelope_extents():
    part = set_screw(**FLAT)
    bb = part.bounding_box()
    assert round(bb.size.Z, 1) == round(FLAT["length"], 1)      # cylinder length along Z
    assert round(bb.size.X, 1) == round(FLAT["d"], 1)           # body diameter on X
    assert round(bb.max.Z, 1) == round(FLAT["length"], 1)       # top (socket) face
    assert round(bb.min.Z, 1) == 0.0                            # bottom (point) end
    assert part.volume > 0


def test_socket_is_blind_and_opens_from_the_top():
    part = set_screw(**FLAT)
    top = FLAT["length"]                                        # 30
    floor = FLAT["length"] - FLAT["socket_depth"]              # 25.5
    assert not _solid_at(part, 0.0, 0.0, top - 0.4, probe=0.3)  # void inside the socket
    assert _solid_at(part, 0.0, 0.0, floor - 0.5, probe=0.3)    # solid below the socket floor
    assert _solid_at(part, 0.0, 0.0, 15.0, probe=0.6)          # solid core mid-body


def test_flat_point_is_a_full_flat_end():
    # A flat point is solid across the whole bottom face: solid near the rim and on the axis.
    part = set_screw(**FLAT)
    assert _solid_at(part, 4.5, 0.0, 0.5, probe=0.3)           # solid near the outer bottom
    assert _solid_at(part, 0.0, 0.0, 0.5, probe=0.3)           # solid on the axis at the bottom


def test_cone_point_removes_the_bottom_outer_corner():
    # Cone tapers from r=6 at z=point_h=5 to a small flat tip (point_d/2=1.5) at z=0. At z=0.5
    # the cone radius is ~1.95, so the outer bottom is void where the flat point is solid.
    cone = set_screw(**CONE)
    flat = set_screw(**FLAT)
    assert not _solid_at(cone, 4.5, 0.0, 0.5, probe=0.3)       # cone: outer bottom cut away
    assert _solid_at(flat, 4.5, 0.0, 0.5, probe=0.3)          # flat: solid there


def test_dog_point_is_a_narrow_pilot():
    # Dog: a point_d/2=4 radius cylinder for z in [0, point_h=4]. On the axis it is solid; the
    # outer ring (r=5, beyond the dog) is void below the shoulder, where the flat point is solid.
    dog = set_screw(**DOG)
    flat = set_screw(**FLAT)
    assert _solid_at(dog, 0.0, 0.0, 2.0, probe=0.4)           # dog present on the axis
    assert not _solid_at(dog, 5.0, 0.0, 2.0, probe=0.3)       # outer ring cut to the dog dia
    assert _solid_at(flat, 5.0, 0.0, 2.0, probe=0.3)         # flat: solid there


def test_cup_point_is_a_concave_recess_with_a_rim():
    # Cup: a conical recess (apex at z=point_h=3 on the axis, mouth point_d/2=4 at z=0). On the
    # axis the bottom is void (inside the recess); the outer rim is solid.
    cup = set_screw(**CUP)
    flat = set_screw(**FLAT)
    assert not _solid_at(cup, 0.0, 0.0, 0.5, probe=0.3)       # recess void on the axis
    assert _solid_at(cup, 5.0, 0.0, 0.5, probe=0.3)          # solid rim near the outer edge
    assert _solid_at(flat, 0.0, 0.0, 0.5, probe=0.3)        # flat: solid on the axis there


@pytest.mark.parametrize("cfg", [FLAT, CONE, DOG, CUP])
def test_each_point_builds_one_solid(cfg):
    part = set_screw(**cfg)
    assert part.volume > 0
    assert len(part.solids()) == 1                            # one fused solid


def test_set_screw_guards():
    with pytest.raises(ValueError):
        set_screw(**{**FLAT, "d": 0.0})                       # non-positive dim
    with pytest.raises(ValueError):
        set_screw(**{**FLAT, "point": "ball"})               # unknown point
    with pytest.raises(ValueError):
        set_screw(**{**FLAT, "socket_af": 11.0})             # socket corner pierces the body wall
    with pytest.raises(ValueError):
        set_screw(**{**CONE, "point_d": 12.0})               # point_d not narrower than the body
    with pytest.raises(ValueError):
        set_screw(**{**CONE, "point_h": None})               # shaped point needs point_h
    with pytest.raises(ValueError):
        set_screw(**{**CONE, "socket_depth": 28.0})          # socket collides with the point
    with pytest.raises(ValueError):
        # leaves a positive but paper-thin core (30 - 5 - 0.05 = 24.95 core 0.05 < _MIN_CORE_MM)
        set_screw(**{**CONE, "socket_depth": 24.95})         # core below the minimum thickness
    with pytest.raises(ValueError):
        set_screw(**{**CONE, "tip_chamfer": 1.0})            # tip_chamfer is flat-only


def _top_face(part):
    from build123d import Axis

    return part.faces().sort_by(Axis.Z)[-1]


@pytest.mark.parametrize("cfg", [FLAT, CONE, DOG, CUP], ids=["flat", "cone", "dog", "cup"])
def test_uncut_set_screw_keeps_the_socket_prism(cfg):
    cut, uncut = set_screw(**cfg), set_screw(**cfg, cut_drive=False)
    prism = math.sqrt(3.0) / 2.0 * cfg["socket_af"] ** 2 * cfg["socket_depth"]
    assert uncut.volume == pytest.approx(cut.volume + prism)


@pytest.mark.parametrize("cfg", [FLAT, CUP], ids=["flat", "cup"])
def test_uncut_socket_end_is_one_full_disc(cfg):
    top = _top_face(set_screw(**cfg, cut_drive=False))
    assert len(top.inner_wires()) == 0
    assert top.area == pytest.approx(math.pi * (cfg["d"] / 2.0) ** 2)


def test_set_screw_cut_drive_defaults_to_cutting_the_socket():
    assert set_screw(**FLAT).volume == set_screw(**FLAT, cut_drive=True).volume
    assert len(_top_face(set_screw(**FLAT)).inner_wires()) == 1


@pytest.mark.parametrize("bad", [
    {**FLAT, "d": 0.0}, {**FLAT, "point": "ball"}, {**FLAT, "socket_af": 11.0},
    {**CONE, "point_d": 12.0}, {**CONE, "point_h": None}, {**CONE, "socket_depth": 24.95},
    {**CONE, "tip_chamfer": 1.0},
])
def test_uncut_set_screw_rejects_what_the_cut_build_rejects(bad):
    with pytest.raises(ValueError):
        set_screw(**bad)
    with pytest.raises(ValueError):
        set_screw(**bad, cut_drive=False)


def _model_segments(symbols):
    """Side-view segments back in model terms, each as a sorted pair of (z, x) points."""
    return sorted(tuple(sorted((round(-u, 6), round(v, 6)) for u, v in segment))
                  for segment in symbols)


def _as_model(segments):
    """Expected (z, x) segments in the form _model_segments returns."""
    return sorted(tuple(sorted((round(z, 6), round(x, 6)) for z, x in s)) for s in segments)


def _pocket(cfg):
    half_width = cfg["socket_af"] / math.sqrt(3.0)
    z_floor, z_top = cfg["length"] - cfg["socket_depth"], cfg["length"]
    return [((z_floor, half_width), (z_top, half_width)),
            ((z_floor, -half_width), (z_top, -half_width)),
            ((z_floor, -half_width), (z_floor, half_width))]


def _cylinder_volume(cfg):
    return math.pi * (cfg["d"] / 2.0) ** 2 * cfg["length"]


_VIEW_CASES = {"flat": FLAT, "cone": CONE, "dog": DOG, "cup": CUP}


@pytest.mark.parametrize("cfg", _VIEW_CASES.values(), ids=_VIEW_CASES.keys())
def test_simplified_views_draw_one_uncut_part_in_both_views(cfg):
    from catalog.models.set_screw import set_screw_views

    views = set_screw_views(**cfg)
    bb = views.front_part.bounding_box()
    assert views.front_part is views.side_part
    assert (bb.size.X, bb.min.Z, bb.max.Z) == pytest.approx((cfg["d"], 0.0, cfg["length"]))
    assert len(_top_face(views.front_part).inner_wires()) == 0


@pytest.mark.parametrize("cfg", _VIEW_CASES.values(), ids=_VIEW_CASES.keys())
def test_head_view_carries_a_hex_socket_mark_of_the_body_diameter(cfg):
    from catalog.drive_marks import DriveMark
    from catalog.models.set_screw import set_screw_views

    assert set_screw_views(**cfg).front_mark == DriveMark("hex_socket", cfg["d"])


def test_flat_point_is_drawn_with_a_square_end():
    from catalog.models.set_screw import set_screw_views

    part = set_screw_views(**{**FLAT, "tip_chamfer": 1.0}).side_part
    assert part.volume == pytest.approx(_cylinder_volume(FLAT))


@pytest.mark.parametrize("cfg", [CONE, DOG], ids=["cone", "dog"])
def test_cone_and_dog_points_are_drawn_as_modelled(cfg):
    from catalog.models.set_screw import set_screw_views

    part = set_screw_views(**cfg).side_part
    assert part.volume == pytest.approx(set_screw(**cfg, cut_drive=False).volume)


def test_cup_point_body_is_drawn_with_a_square_end():
    from catalog.models.set_screw import set_screw_views

    assert set_screw_views(**CUP).side_part.volume == pytest.approx(_cylinder_volume(CUP))


@pytest.mark.parametrize("cfg", [FLAT, CONE, DOG], ids=["flat", "cone", "dog"])
def test_side_view_draws_only_the_socket_pocket(cfg):
    from catalog.models.set_screw import set_screw_views

    symbols = set_screw_views(**cfg).side_symbols
    assert _model_segments(symbols) == _as_model(_pocket(cfg))


def test_cup_recess_is_two_lines_from_the_mouth_to_the_apex():
    from catalog.models.set_screw import set_screw_views

    mouth, apex = CUP["point_d"] / 2.0, CUP["point_h"]
    expected = _pocket(CUP) + [((0.0, mouth), (apex, 0.0)), ((0.0, -mouth), (apex, 0.0))]

    symbols = set_screw_views(**CUP).side_symbols
    assert _model_segments(symbols) == _as_model(expected)


@pytest.mark.parametrize("bad", [{**CUP, "point_d": 12.0}, {**CUP, "point_h": None},
                                 {**FLAT, "socket_af": 11.0}])
def test_simplified_views_reject_what_the_build_rejects(bad):
    from catalog.models.set_screw import set_screw_views

    with pytest.raises(ValueError):
        set_screw_views(**bad)


def test_registry_hands_out_the_simplified_views_of_a_set_screw():
    from catalog.drive_marks import DriveMark
    from catalog.models._registry import simplified_views

    assert simplified_views("set_screw", DOG).front_mark == DriveMark("hex_socket", DOG["d"])


_THREAD_START = {"flat": (FLAT, 0.0), "cone": (CONE, CONE["point_h"]),
                 "dog": (DOG, DOG["point_h"]), "cup": (CUP, 0.0)}


def _flank(cfg):
    return cfg["socket_af"] / math.sqrt(3.0)


@pytest.mark.parametrize("case", _THREAD_START)
def test_thread_runs_from_the_point_end_to_the_socket_end(case):
    from catalog.models.set_screw import set_screw_views
    from catalog.views import ThreadRun

    cfg, z_start = _THREAD_START[case]
    half_gap = (cfg["d"] / 2.0 - _flank(cfg)) / 2.0

    assert set_screw_views(**cfg).side_threads == (
        ThreadRun(z_from=z_start, z_to=cfg["length"], radius=cfg["d"] / 2.0,
                  max_inset=pytest.approx(half_gap)),)


@pytest.mark.parametrize("case", _THREAD_START)
def test_thread_lines_print_between_the_outline_and_the_pocket_flank(tmp_path, case):
    import xml.etree.ElementTree as ET

    from catalog.models.set_screw import set_screw_views
    from catalog.render import DEFAULT_AXIS_Z, render_two_views

    cfg, _ = _THREAD_START[case]
    views = set_screw_views(**cfg)
    out = tmp_path / f"{case}.svg"
    render_two_views(views.side_part, DEFAULT_AXIS_Z, str(out), views=views, thread_dots=2.5)

    thread = next(g for g in ET.fromstring(out.read_text()).iter() if g.get("id") == "Thread")
    offsets = {round(abs(float(line.get(y))), 6) for line in thread for y in ("y1", "y2")}
    width = float(thread.get("stroke-width"))
    assert len(thread) == 2
    assert all(_flank(cfg) + width < v < cfg["d"] / 2.0 - width for v in offsets)
