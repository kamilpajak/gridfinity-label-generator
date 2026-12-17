import math

import pytest
from build123d import Box, Pos

from catalog.models.shoulder_screw import shoulder_screw

# ISO 7379 fixture: shoulder 12 (the designating diameter) with its M10 thread envelope
DK = 18.0
K = 8.9
D_SHOULDER = 12.0
SHOULDER_LEN = 30.0
D_THREAD = 10.0
THREAD_LEN = 16.0
SOCKET_AF = 6.0
SOCKET_DEPTH = 4.9
TIP_CHAMFER = 1.2
TIP_Z = -(SHOULDER_LEN + THREAD_LEN)             # -46.0, the free end of the thread envelope


def _part(**over):
    cfg = dict(dk=DK, k=K, d_shoulder=D_SHOULDER, shoulder_len=SHOULDER_LEN,
               d_thread=D_THREAD, thread_len=THREAD_LEN, socket_af=SOCKET_AF,
               socket_depth=SOCKET_DEPTH, tip_chamfer=TIP_CHAMFER)
    cfg.update(over)
    return shoulder_screw(**cfg)


def _solid_at(part, x, y, z, probe=0.4):
    """Part ∩ a small box at (x, y, z). build123d returns None when the overlap is empty."""
    return part.intersect(Pos(x, y, z) * Box(probe, probe, probe)) is not None


def test_envelope_head_above_bearing_plane_body_below():
    part = _part()
    bb = part.bounding_box()
    assert round(bb.size.X, 1) == round(DK, 1)         # head is the widest diameter (X)
    assert round(bb.size.Y, 1) == round(DK, 1)         # ... and axisymmetric (Y)
    assert round(bb.max.Z, 1) == round(K, 1)           # head top at z=k
    assert round(bb.min.Z, 1) == round(TIP_Z, 1)       # thread free end at -(shoulder+thread)


def test_blind_hex_socket_in_head_top():
    part = _part()
    assert not _solid_at(part, 0.0, 0.0, K - 0.3)                  # inside the socket: void
    assert _solid_at(part, 0.0, 0.0, K - SOCKET_DEPTH - 0.5)       # below the socket floor: solid
    # radial wall beyond the hex circumradius (6/sqrt(3)=3.46) but inside the head (r=9)
    assert _solid_at(part, 4.2, 0.0, K - 0.3)


def test_head_overhangs_the_shoulder():
    part = _part()
    x = (D_SHOULDER + DK) / 4.0                        # 7.5: between shoulder r=6 and head r=9
    assert _solid_at(part, x, 0.0, K / 2.0)            # inside the head band
    assert not _solid_at(part, x, 0.0, -1.0)           # below the bearing plane: overhang is air


def test_shoulder_cylinder_reads_d_shoulder():
    part = _part()
    r = D_SHOULDER / 2.0
    z = -SHOULDER_LEN / 2.0
    assert _solid_at(part, r - 0.6, 0.0, z)            # solid up to the shoulder wall
    assert not _solid_at(part, r + 0.6, 0.0, z)        # void beyond it


def test_thread_envelope_is_reduced_below_the_shoulder():
    # the defining ISO 7379 step: shoulder d=12 -> M10 thread envelope d=10
    part = _part()
    z = -SHOULDER_LEN - 1.0
    assert _solid_at(part, D_THREAD / 2.0 - 0.6, 0.0, z)       # inside the thread envelope
    assert not _solid_at(part, D_THREAD / 2.0 + 0.6, 0.0, z)   # between thread r=5 and shoulder r=6


def test_thread_tip_lead_chamfer():
    part = _part()
    r = D_THREAD / 2.0
    assert not _solid_at(part, r - 0.2, 0.0, TIP_Z + 0.2)      # 45-deg lead trims the corner
    assert not _solid_at(part, 0.0, 0.0, TIP_Z - 0.6)          # nothing below the tip


def test_thread_without_chamfer_is_flat_bottomed():
    part = _part(tip_chamfer=None)
    assert _solid_at(part, D_THREAD / 2.0 - 0.2, 0.0, TIP_Z + 0.2)   # corner intact
    assert round(part.bounding_box().min.Z, 1) == round(TIP_Z, 1)


def test_single_fused_solid():
    part = _part()
    assert len(part.solids()) == 1
    assert part.volume > 0


def test_guards():
    with pytest.raises(ValueError):
        _part(dk=0.0)                        # non-positive dim
    with pytest.raises(ValueError):
        _part(thread_len=-1.0)               # non-positive dim
    with pytest.raises(ValueError):
        _part(d_thread=D_SHOULDER)           # thread not reduced below the shoulder
    with pytest.raises(ValueError):
        _part(d_shoulder=DK)                 # head does not overhang the shoulder
    with pytest.raises(ValueError):
        _part(socket_depth=K)                # socket not blind (no floor left)
    with pytest.raises(ValueError):
        _part(socket_af=16.0)                # socket reaches r=9.24 >= dk/2 - wall
    with pytest.raises(ValueError):
        _part(tip_chamfer=D_THREAD)          # rejected by _screw_shank (chamfer >= radius)


def _top_face(part):
    from build123d import Axis

    return part.faces().sort_by(Axis.Z)[-1]


def test_uncut_shoulder_screw_keeps_the_socket_prism():
    prism = math.sqrt(3.0) / 2.0 * SOCKET_AF ** 2 * SOCKET_DEPTH
    assert _part(cut_drive=False).volume == pytest.approx(_part().volume + prism)


def test_uncut_shoulder_screw_head_top_is_one_full_disc():
    top = _top_face(_part(cut_drive=False))
    assert len(top.inner_wires()) == 0
    assert top.area == pytest.approx(math.pi * (DK / 2.0) ** 2)


def test_shoulder_screw_cut_drive_defaults_to_cutting_the_socket():
    assert _part().volume == _part(cut_drive=True).volume
    assert len(_top_face(_part()).inner_wires()) == 1


@pytest.mark.parametrize("bad", [
    {"dk": 0.0}, {"d_thread": D_SHOULDER}, {"d_shoulder": DK}, {"socket_depth": K},
    {"socket_af": 16.0}, {"tip_chamfer": D_THREAD},
])
def test_uncut_shoulder_screw_rejects_what_the_cut_build_rejects(bad):
    with pytest.raises(ValueError):
        _part(**bad)
    with pytest.raises(ValueError):
        _part(**bad, cut_drive=False)


def _shape(**over):
    return {**dict(dk=DK, k=K, d_shoulder=D_SHOULDER, shoulder_len=SHOULDER_LEN,
                   d_thread=D_THREAD, thread_len=THREAD_LEN, socket_af=SOCKET_AF,
                   socket_depth=SOCKET_DEPTH, tip_chamfer=TIP_CHAMFER), **over}


def test_simplified_views_draw_one_uncut_part_with_a_square_end():
    from catalog.models.shoulder_screw import shoulder_screw_views

    views = shoulder_screw_views(**_shape())
    plain = _part(tip_chamfer=None, cut_drive=False)
    bb = views.front_part.bounding_box()
    assert views.front_part is views.side_part
    assert views.front_part.volume == pytest.approx(plain.volume)
    assert (bb.size.X, bb.min.Z, bb.max.Z) == pytest.approx((DK, TIP_Z, K))


def test_head_view_carries_a_hex_socket_mark_of_the_head():
    from catalog.drive_marks import DriveMark
    from catalog.models.shoulder_screw import shoulder_screw_views

    assert shoulder_screw_views(**_shape()).front_mark == DriveMark("hex_socket", DK)


def test_side_view_pocket_sits_in_the_head():
    from catalog.models.shoulder_screw import shoulder_screw_views

    half_width, z_floor = SOCKET_AF / math.sqrt(3.0), K - SOCKET_DEPTH
    expected = [((z_floor, half_width), (K, half_width)),
                ((z_floor, -half_width), (K, -half_width)),
                ((z_floor, -half_width), (z_floor, half_width))]

    symbols = shoulder_screw_views(**_shape()).side_symbols
    model = sorted(tuple(sorted((round(-u, 6), round(v, 6)) for u, v in s)) for s in symbols)
    assert model == sorted(tuple(sorted((round(z, 6), round(x, 6)) for z, x in s))
                           for s in expected)


def test_registry_hands_out_the_simplified_views_of_a_shoulder_screw():
    from catalog.drive_marks import DriveMark
    from catalog.models._registry import simplified_views

    assert simplified_views("shoulder_screw", _shape()).front_mark == DriveMark("hex_socket", DK)


def test_thread_runs_over_the_thread_envelope_only():
    from catalog.models.shoulder_screw import shoulder_screw_views
    from catalog.views import ThreadRun

    assert shoulder_screw_views(**_shape()).side_threads == (
        ThreadRun(z_from=TIP_Z, z_to=-SHOULDER_LEN, radius=D_THREAD / 2),)
