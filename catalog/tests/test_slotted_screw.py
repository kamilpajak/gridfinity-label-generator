import math

import pytest
from build123d import Box, Pos

from catalog.models.slotted_screw import _pan_arc, slotted_screw, slotted_screw_axial_view
from catalog.render import DEFAULT_AXIS_Z

# Synthetic fixtures (NOT real standards). Head z in [0, k] (raised -> k+raised_f); shank z in
# [-length, 0]. Slot: width drive_w in X, spans Y edge-to-edge (horizontal in the end view), depth
# drive_t from the crown.
CHEESE = dict(head="cheese", drive="slot", dk=16.0, k=6.0, length=30.0, d_shank=10.0,
              drive_w=2.5, drive_t=2.0)
PAN = {**CHEESE, "head": "pan"}
# Default pan corner (radius k/2 = 3, centre z = 3) meets the 5 degree wall on a ring at z = 3.26.
_PAN_RING_Z = 3.0 + 3.0 * math.sin(math.radians(5.0))
CSK = {**CHEESE, "head": "countersunk"}
RAISED = {**CHEESE, "head": "raised", "k": 5.0, "raised_f": 1.5}       # cone k=5, lens to z=6.5
CROSS = {**CHEESE, "drive": "cross", "drive_m": 8.0, "drive_w": 2.0, "drive_t": 2.0}
# Domed pan: a dome of radius 12 centred on the axis over a cylindrical rim.
PAN_DOME = {**CROSS, "head": "pan", "pan_dome_r": 12.0}
PAN_DOME_RIM = PAN_DOME["k"] - 12.0 + math.sqrt(12.0 ** 2 - (PAN_DOME["dk"] / 2) ** 2)   # 2.944


def _solid_at(part, x, y, z, probe=0.5):
    """True if the part has material in a small cube centered at (x, y, z).

    build123d ``intersect`` returns None on empty overlap (do NOT use Box(mode=INTERSECT)
    inside a BuildPart -- it raises on empty overlap)."""
    return part.intersect(Pos(x, y, z) * Box(probe, probe, probe)) is not None


def test_envelope_extents():
    part = slotted_screw(**CHEESE)
    bb = part.bounding_box()
    assert round(bb.max.Z, 1) == round(CHEESE["k"], 1)                  # cheese flat top at z=k
    assert round(bb.min.Z, 1) == round(-CHEESE["length"], 1)           # shank free end
    assert round(bb.size.X, 1) == round(CHEESE["dk"], 1)              # head diameter on X
    assert part.volume > 0


def test_shank_hangs_below_the_bearing_plane():
    part = slotted_screw(**CHEESE)
    assert _solid_at(part, 0.0, 0.0, -15.0, probe=0.6)                # solid mid-shank
    assert _solid_at(part, 0.0, 0.0, 3.0, probe=0.6)                  # solid mid-head
    assert not _solid_at(part, 7.0, 0.0, -1.0, probe=0.3)            # outside the shank (r=5) below z=0


def test_countersunk_cone_removes_outer_head_material_cheese_keeps():
    # cheese: cylinder r=8 for all z in [0,6]. csk: cone r=5 at z=0 -> r=8 at z=6, so at z=3 the
    # cone radius is 6.5. Probe (7.5,0,3): cheese solid (7.5<8), csk void (7.5>6.5).
    cheese = slotted_screw(**CHEESE)
    csk = slotted_screw(**CSK)
    assert _solid_at(cheese, 7.5, 0.0, 3.0, probe=0.3)               # cheese: solid outer wall
    assert not _solid_at(csk, 7.5, 0.0, 3.0, probe=0.3)            # csk: cone cut away there


def test_pan_top_corner_falls_away_from_the_rim_cheese_keeps():
    # pan: the top corner is rounded (default radius k/2 = 3, centre at x=4.73, z=3), so at
    # z=5.5 the head reaches x=6.4 only and radius 7 is void where the cheese cylinder is solid.
    # Probe OFF the slot band (|x| > drive_w/2; the slot spans Y).
    cheese = slotted_screw(**CHEESE)
    pan = slotted_screw(**PAN)
    assert _solid_at(cheese, 7.0, 0.0, 5.5, probe=0.3)              # cheese: solid near top rim
    assert not _solid_at(pan, 7.0, 0.0, 5.5, probe=0.3)           # pan: rounded away there


def test_pan_head_has_a_side_wall():
    part = slotted_screw(**PAN)
    assert _solid_at(part, PAN["dk"] / 2 - 0.4, 0.0, PAN["k"] / 2)


def test_pan_head_keeps_its_envelope():
    bb = slotted_screw(**PAN).bounding_box()
    assert round(bb.size.X, 1) == PAN["dk"]
    assert round(bb.max.Z, 1) == PAN["k"]


def test_pan_head_top_is_not_a_full_dome():
    part = slotted_screw(**PAN)
    assert not _solid_at(part, PAN["dk"] / 2 - 0.2, 0.0, PAN["k"] - 0.2)


def test_slotted_pan_head_has_a_flat_top():
    # Off the slot band and 4 mm from the axis the flat top is still at z=k; a spherical cap
    # from the bearing face has already dropped to z=5.0 there.
    part = slotted_screw(**PAN)
    assert _solid_at(part, 4.0, 0.0, PAN["k"] - 0.2, probe=0.3)


def test_slotted_pan_top_corner_is_an_arc_not_a_chamfer():
    # At z=5 the radius-3 corner (centre x=4.73, z=3) reaches x=6.97; a straight chamfer from the
    # wall top to the flat top reaches x=5.82 only.
    assert _solid_at(slotted_screw(**PAN), 6.4, 0.0, 5.0, probe=0.3)


def test_pan_wall_meets_the_corner_tangent():
    arc = _pan_arc(PAN["dk"], PAN["k"], None, None)
    (x, z), rad = arc.at(arc.start_deg), math.radians(arc.start_deg)
    wall = (x - PAN["dk"] / 2, z)                       # from the rim on the bearing face
    assert wall[0] * math.cos(rad) + wall[1] * math.sin(rad) == pytest.approx(0.0, abs=1e-9)


def _visible_edges(part, origin, up):
    return part.project_to_viewport(viewport_origin=origin, viewport_up=up)[0]


@pytest.mark.parametrize("shape", [CHEESE, PAN, PAN_DOME, {**CROSS, "head": "pan"}, RAISED],
                         ids=["cheese", "pan", "pan_dome", "pan_cross", "raised"])
def test_axial_view_of_the_uncut_head_draws_only_its_outline(shape):
    # A tangent edge or the seam of a revolved face would show as a second circle or a radial bar.
    part, _ = slotted_screw_axial_view(**shape)
    edges = _visible_edges(part, DEFAULT_AXIS_Z.front_origin, DEFAULT_AXIS_Z.front_up)
    sizes = [(round(e.bounding_box().size.X, 3), round(e.bounding_box().size.Y, 3)) for e in edges]
    assert sizes == [(shape["dk"], shape["dk"])]


def _side_view_uprights(shape):
    """Visible edges of the side view that stand across the screw axis, as (z, length) pairs.
    The bearing face (z = 0, as long as dk) and the shank end (z = -length, as long as d_shank)
    give the scale of the view."""
    edges = _visible_edges(slotted_screw(**shape), DEFAULT_AXIS_Z.side_origin,
                           DEFAULT_AXIS_Z.side_up)
    upright = [(e.bounding_box().center().X, e.bounding_box().size.Y) for e in edges
               if e.bounding_box().size.X < 0.5 and e.bounding_box().size.Y > 1.0]
    x_face = next(x for x, h in upright if abs(h - shape["dk"]) < 0.01)
    x_end = next(x for x, h in upright if abs(h - shape["d_shank"]) < 0.01)
    per_mm = (x_face - x_end) / shape["length"]
    return [(round((x - x_face) / per_mm, 2), round(h, 2)) for x, h in upright]


@pytest.mark.parametrize("drive_t", [2.0, 3.5],
                         ids=["slot_above_the_ring", "slot_through_the_ring"])
def test_slotted_pan_side_view_draws_no_line_where_wall_meets_corner(drive_t):
    uprights = _side_view_uprights({**PAN, "drive_t": drive_t})
    assert [(z, h) for z, h in uprights if abs(z - _PAN_RING_Z) < 0.1] == []


def test_slotted_pan_side_view_keeps_the_slot_floor():
    # The floor (z = 4.0) ends on the rounded corner, above the ring where the wall ends.
    uprights = _side_view_uprights(PAN)
    floor_z = PAN["k"] - PAN["drive_t"]
    assert [h for z, h in uprights if abs(z - floor_z) < 0.1] == [PAN["drive_w"]]


def test_pan_corner_radius_sets_how_much_of_the_top_stays_flat():
    # At x=6.85 a corner of 1.0 (flat top out to x=6.56) is still at z=5.96; the default corner
    # of k/2 = 3.0 (flat top out to x=4.73) has dropped to z=5.12.
    sharp = slotted_screw(**{**PAN, "pan_corner_r": 1.0})
    default = slotted_screw(**PAN)
    assert _solid_at(sharp, 7.0, 0.0, PAN["k"] - 0.2, probe=0.3)
    assert not _solid_at(default, 7.0, 0.0, PAN["k"] - 0.2, probe=0.3)


def test_domed_pan_head_keeps_its_envelope():
    bb = slotted_screw(**PAN_DOME, cut_drive=False).bounding_box()
    assert round(bb.size.X, 1) == PAN_DOME["dk"]
    assert round(bb.max.Z, 1) == PAN_DOME["k"]


def test_domed_pan_head_has_a_cylindrical_rim():
    part = slotted_screw(**PAN_DOME, cut_drive=False)
    r = PAN_DOME["dk"] / 2
    assert _solid_at(part, r - 0.2, 0.0, 0.3, probe=0.3)                 # full radius at the base
    assert _solid_at(part, r - 0.2, 0.0, PAN_DOME_RIM - 0.3, probe=0.3)  # and at the rim top


def test_domed_pan_head_dome_has_the_given_radius():
    # 5 mm from the axis the radius-12 dome is at z = 6 - 12 + sqrt(144 - 25) = 4.909.
    part = slotted_screw(**PAN_DOME, cut_drive=False)
    assert _solid_at(part, 5.0, 0.0, 4.909 - 0.3, probe=0.3)
    assert not _solid_at(part, 5.0, 0.0, 4.909 + 0.3, probe=0.3)
    assert not _solid_at(part, PAN_DOME["dk"] / 2 - 0.3, 0.0, PAN_DOME_RIM + 1.0, probe=0.3)


def test_slot_cuts_into_the_flat_pan_top():
    part = slotted_screw(**PAN)
    floor = PAN["k"] - PAN["drive_t"]                              # 4.0
    assert not _solid_at(part, 0.0, 0.0, 5.0, probe=0.3)          # void inside the slot on the axis
    assert not _solid_at(part, 0.0, 4.0, 5.0, probe=0.3)          # and along it, under the flat top
    assert _solid_at(part, 3.0, 0.0, 5.0, probe=0.3)              # solid off the slot in X
    assert _solid_at(part, 0.0, 0.0, floor - 0.5, probe=0.3)      # solid below the floor (blind)


def test_cross_cuts_into_the_pan_dome():
    # At z=5.5 the tapered arm still reaches x=3.3, under the dome surface (z=5.62 at x=3).
    part = slotted_screw(**PAN_DOME)
    floor = PAN_DOME["k"] - PAN_DOME["drive_t"]                    # 4.0
    assert not _solid_at(part, 3.0, 0.0, 5.5, probe=0.2)          # void on the +X arm
    assert not _solid_at(part, 0.0, 3.0, 5.5, probe=0.2)          # void on the +Y arm
    assert _solid_at(part, 2.1, 2.1, 5.3, probe=0.2)              # solid on the 45-degree diagonal
    assert _solid_at(part, 0.0, 0.0, floor - 0.5, probe=0.3)      # solid below the floor (blind)


def test_raised_lens_adds_material_above_the_cone_top():
    # raised: cone top flat at z=k=5; a lens rises to z=6.5. csk (no lens) is empty above z=5.
    # Probe OFF the slot band (x=3, |x| > drive_w/2; the slot now spans Y) so the center slot does
    # not cut the probed point; the lens radius at z=5.8 is ~5.5, so radius 3 sits inside the lens.
    raised = slotted_screw(**RAISED)
    csk = slotted_screw(**{**CSK, "k": 5.0})
    assert _solid_at(raised, 3.0, 0.0, 5.8, probe=0.3)             # raised: lens off-axis, above the cone
    assert not _solid_at(csk, 3.0, 0.0, 5.8, probe=0.3)          # csk: nothing above the flat top


def test_slot_is_blind_and_spans_edge_to_edge():
    part = slotted_screw(**CHEESE)
    floor = CHEESE["k"] - CHEESE["drive_t"]                        # 4.0
    assert not _solid_at(part, 0.0, 0.0, 5.0, probe=0.3)          # void inside the slot on the axis
    assert not _solid_at(part, 0.0, 7.5, 5.0, probe=0.3)         # slot reaches near the head edge (spans Y)
    assert _solid_at(part, 3.0, 0.0, 5.0, probe=0.3)            # solid off the slot in X
    assert _solid_at(part, 0.0, 0.0, floor - 0.5, probe=0.3)    # solid below the slot floor (blind)


def test_cross_is_a_four_arm_recess_and_blind():
    part = slotted_screw(**CROSS)
    floor = CROSS["k"] - CROSS["drive_t"]                         # 4.0
    assert not _solid_at(part, 3.0, 0.0, 5.7, probe=0.2)         # void on the +X arm
    assert not _solid_at(part, 0.0, 3.0, 5.7, probe=0.2)        # void on the +Y arm
    assert _solid_at(part, 2.1, 2.1, 5.7, probe=0.2)           # solid on the 45-degree diagonal
    assert _solid_at(part, 0.0, 0.0, floor - 0.5, probe=0.3)   # solid below the recess floor (blind)


@pytest.mark.parametrize("head", ["cheese", "pan", "countersunk", "raised"])
@pytest.mark.parametrize("drive", ["slot", "cross"])
def test_every_head_and_drive_builds_one_solid(head, drive):
    cfg = {**CHEESE, "head": head, "drive": drive}
    if head == "raised":
        cfg = {**cfg, "k": 5.0, "raised_f": 1.5}
    if drive == "cross":
        cfg = {**cfg, "drive_m": 8.0, "drive_w": 2.0, "drive_t": 2.0}
    part = slotted_screw(**cfg)
    assert part.volume > 0
    assert len(part.solids()) == 1                                # head + shank fused


@pytest.mark.parametrize("base", [CHEESE, CROSS], ids=["slot", "cross"])
def test_domed_pan_head_builds_one_solid_with_either_drive(base):
    part = slotted_screw(**{**base, "head": "pan", "pan_dome_r": 12.0})
    assert part.volume > 0
    assert len(part.solids()) == 1


def test_crown_r_breaks_the_cheese_top_edge():
    plain = slotted_screw(**CHEESE)
    crowned = slotted_screw(**{**CHEESE, "crown_r": 1.0})
    assert len(crowned.solids()) == 1 and crowned.volume > 0
    assert crowned.volume < plain.volume            # 45-deg edge break removes material


def test_slotted_screw_guards():
    with pytest.raises(ValueError):
        slotted_screw(**{**CHEESE, "dk": 0.0})                    # non-positive dim
    with pytest.raises(ValueError):
        slotted_screw(**{**CHEESE, "head": "button"})            # unknown head
    with pytest.raises(ValueError):
        slotted_screw(**{**CHEESE, "drive": "torx"})             # unknown drive
    with pytest.raises(ValueError):
        slotted_screw(**{**CHEESE, "d_shank": 16.0})             # shank not narrower than the head
    with pytest.raises(ValueError):
        slotted_screw(**{**CHEESE, "head": "raised", "raised_f": None})   # raised needs raised_f
    with pytest.raises(ValueError):
        slotted_screw(**{**CHEESE, "crown_r": 10.0})             # crown_r not < min(dk/2, k)
    with pytest.raises(ValueError):
        slotted_screw(**{**PAN, "crown_r": 1.0})                 # crown_r is cheese-only
    with pytest.raises(ValueError):
        slotted_screw(**{**CROSS, "drive_m": None})              # cross needs drive_m
    with pytest.raises(ValueError):
        slotted_screw(**{**CROSS, "drive_w": 8.0})               # cross drive_w not < drive_m
    with pytest.raises(ValueError):
        slotted_screw(**{**CHEESE, "drive_t": 6.0})              # recess not blind (drive_t >= k)
    with pytest.raises(ValueError):
        # CHEESE k=6; drive_t=5.95 leaves a 0.05 mm floor < _MIN_FLOOR_MM -> raises
        slotted_screw(**{**CHEESE, "drive_t": 5.95})   # floor below the minimum thickness


@pytest.mark.parametrize("bad, message", [
    ({**CHEESE, "pan_corner_r": 1.0}, "only to the pan head"),
    ({**CHEESE, "pan_dome_r": 12.0}, "only to the pan head"),
    ({**PAN, "pan_corner_r": 1.0, "pan_dome_r": 12.0}, "not both"),
    ({**PAN, "pan_corner_r": 0.0}, "need pan_corner_r > 0"),
    ({**PAN, "pan_corner_r": 9.0}, "no flat top"),
    ({**PAN, "pan_dome_r": 0.0}, "need pan_dome_r > 0"),
    ({**PAN, "pan_dome_r": 7.0}, "must be >= dk/2"),
    ({**PAN, "pan_dome_r": 8.0}, "side wall"),           # hemisphere taller than k: no rim left
    ({**PAN, "pan_dome_r": 25.0 / 3.0}, "side wall"),    # dome springs from the bearing face
])
def test_pan_profile_guards(bad, message):
    with pytest.raises(ValueError, match=message):
        slotted_screw(**bad)


def test_uncut_drive_keeps_the_slot_material():
    cut, uncut = slotted_screw(**CHEESE), slotted_screw(**CHEESE, cut_drive=False)
    assert uncut.volume > cut.volume
    assert _solid_at(uncut, 0.0, 0.0, CHEESE["k"] - 0.5, probe=0.3)
    assert not _solid_at(cut, 0.0, 0.0, CHEESE["k"] - 0.5, probe=0.3)


def test_slot_symbol_is_one_45_degree_line_across_the_head():
    _, segs = slotted_screw_axial_view(**CHEESE)
    r = CHEESE["dk"] / 2 / math.sqrt(2)
    assert len(segs) == 1
    (x1, y1), (x2, y2) = segs[0]
    assert [x1, y1, x2, y2] == pytest.approx([-r, -r, r, r], abs=1e-9)


def test_cross_symbol_spans_the_recess_not_the_head():
    _, segs = slotted_screw_axial_view(**CROSS)
    assert len(segs) == 2
    for (x1, y1), (x2, y2) in segs:
        assert math.hypot(x2 - x1, y2 - y1) == pytest.approx(CROSS["drive_m"])
    assert {round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180) for a, b in segs} == {45, 135}


def test_cross_axial_view_without_drive_m_is_rejected():
    with pytest.raises(ValueError):
        slotted_screw_axial_view(**{**CROSS, "drive_m": None})
