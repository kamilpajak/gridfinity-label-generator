"""Slotted & cross-recess machine screw family generator (DIN 84/85/963/964/965/966/7985,
ISO 1207/1580/2009/2010/7045/7046/7047).

A smooth cylindrical shank (envelope-only, no drawn thread) with a shaped head on top and a slot
or cross recess cut into the head. Two orthogonal features select the standard: ``head`` picks the
head silhouette (cheese / pan / countersunk / raised) and ``drive`` picks the recess (slot /
cross). The shank reuses the shared ``_screw_shank`` (top face on the under-head bearing plane
z=0, built down -Z); the head is built above z=0 so a plain add() fuses head and shank into one
solid.

Flat-topped heads (cheese, countersunk) are one revolve of a straight-segment XZ meridian (the
deterministic set_screw technique). The pan head is one revolved meridian too, a side wall closed
by one arc (see ``_PanArc``). The raised lens reuses the cap_nut spherical-cap idiom: a Sphere
trimmed by a Box to a cap of the required height seated on its base circle (the sphere radius
is derived, R = (r**2 + h**2) / (2h)). The cross recess is a REPRESENTATIVE tapered-pyramidal icon
(a lofted four-arm cutter), not the dimensioned ISO 4757 curve. Modelled axis-along-Z: under the
default camera the front view is the head end view and the side view is the horizontal
head+shank elevation. The catalog draws both views in ISO 6410-3 simplified form
(``slotted_screw_views``).
"""
import math
from typing import NamedTuple

from build123d import (
    BuildPart, BuildSketch, BuildLine, Polygon, Polyline, Line, Rectangle, Sphere, Box, Edge, Face,
    Plane, Axis, Align, Mode, Locations, add, revolve, loft, make_face,
)
from OCP.BRep import BRep_Builder
from OCP.GeomAbs import GeomAbs_CN
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS
from OCP.TopTools import TopTools_IndexedDataMapOfShapeListOfShape

from catalog.drive_marks import DriveMark
from catalog.models.screw_common import _screw_shank
from catalog.views import SimplifiedViews, ThreadRun, side_segment

_HEADS = ("cheese", "pan", "countersunk", "raised")
_DRIVES = ("slot", "cross")
_RECESS_EPS = 0.05           # drive cutter overshoot above the crown for a clean rim cut
_CROSS_TAPER = 0.35          # cross floor arm-span as a fraction of the surface span (converging)
_SLOT_OVERHANG = 2.0         # slot cutter length past the head diameter, so it spans edge-to-edge
_CROSS_LINE_OFFSET = 0.25    # side-view cross lines at +-drive_m / 4 (ISO 6410-3 Table 1 rows 5, 7 and 9)
_MIN_FLOOR_MM = 0.1          # minimum head metal left below the blind recess floor
_PAN_WALL_TAPER_DEG = 5.0    # representative: ISO 1580 Figure 1 gives only "max 5 deg"
_PAN_CORNER_K_RATIO = 0.5    # representative corner radius / k when a pan head is given no radius
_PAN_MIN_WALL_MM = 0.1       # shortest side wall a pan head keeps below its arc
_TANGENT_MIN_COS = 1.0 - 1e-9   # two face normals this close are one direction (0.003 degrees)


def _cap_sphere(base_r: float, base_z: float, height: float) -> tuple[float, float]:
    """(radius, centre z) of the sphere whose cap of ``height`` stands on the circle of radius
    ``base_r`` at plane ``z = base_z``."""
    sphere_r = (base_r ** 2 + height ** 2) / (2.0 * height)
    return sphere_r, base_z + height - sphere_r


def _spherical_cap(base_r: float, base_z: float, height: float):
    """A solid spherical cap of ``height`` seated on the circle of radius ``base_r`` at plane
    ``z = base_z`` (apex at ``base_z + height``). Built as a full Sphere trimmed to the half-space
    ``z >= base_z`` -- the cap_nut idiom (deterministic, no arc-meridian). The cap's flat base
    circle has radius exactly ``base_r``."""
    assert height > 0, f"_spherical_cap requires height > 0, got {height}"
    sphere_r, z_c = _cap_sphere(base_r, base_z, height)
    big = 4.0 * (sphere_r + height + abs(base_z))                 # trim box, larger than the cap
    with BuildPart() as cap:
        with Locations((0.0, 0.0, z_c)):
            Sphere(radius=sphere_r)
        with Locations((0.0, 0.0, base_z - big / 2.0)):
            Box(big, big, big, mode=Mode.SUBTRACT)                # keep only z >= base_z
    return cap.part


class _PanArc(NamedTuple):
    """The (x, z) arc that closes a pan head above its side wall. It runs from ``start_deg``,
    where the wall ends, to 90 degrees, where it reaches z = k at x = ``cx``."""
    cx: float
    cz: float
    radius: float
    start_deg: float

    def at(self, deg: float) -> tuple[float, float]:
        rad = math.radians(deg)
        return self.cx + self.radius * math.cos(rad), self.cz + self.radius * math.sin(rad)

    def top_z(self, x: float) -> float:
        """Height of the head top at radius ``x``: flat out to ``cx``, then on the arc."""
        if x <= self.cx:
            return self.cz + self.radius
        return self.cz + math.sqrt(self.radius ** 2 - (x - self.cx) ** 2)


def _pan_arc(dk: float, k: float, corner_r: float | None, dome_r: float | None) -> _PanArc:
    """With ``dome_r``: a dome centred on the axis over a cylindrical rim (ISO 7045 Figure 1).
    Otherwise: a top corner of radius ``corner_r`` (default ``_PAN_CORNER_K_RATIO * k``), tangent
    to a wall tapered by ``_PAN_WALL_TAPER_DEG`` and to a flat top (ISO 1580 Figure 1)."""
    if dome_r is not None:
        return _PanArc(0.0, k - dome_r, dome_r, math.degrees(math.acos(dk / 2.0 / dome_r)))
    if corner_r is None:
        corner_r = _PAN_CORNER_K_RATIO * k
    taper = math.radians(_PAN_WALL_TAPER_DEG)
    flat_x = dk / 2.0 - k * math.tan(taper) - corner_r * math.tan((math.pi / 2.0 - taper) / 2.0)
    return _PanArc(flat_x, k - corner_r, corner_r, _PAN_WALL_TAPER_DEG)


def _hide_tangent_edges(part) -> None:
    """Flags as CN every edge where two different faces meet with the same normal.
    build123d 0.11.1 draws the edge between two tangent faces (HLR class Rg1Line) as a visible
    line; an edge flagged CN is not drawn."""
    ancestors = TopTools_IndexedDataMapOfShapeListOfShape()
    TopExp.MapShapesAndAncestors_s(part.wrapped, TopAbs_EDGE, TopAbs_FACE, ancestors)
    for i in range(1, ancestors.Extent() + 1):
        faces = [TopoDS.Face_s(f) for f in ancestors.FindFromIndex(i)]
        if len(faces) != 2 or faces[0].IsSame(faces[1]):
            continue
        edge = TopoDS.Edge_s(ancestors.FindKey(i))
        mid = Edge(edge).position_at(0.5)
        if Face(faces[0]).normal_at(mid).dot(Face(faces[1]).normal_at(mid)) > _TANGENT_MIN_COS:
            BRep_Builder().Continuity(edge, faces[0], faces[1], GeomAbs_CN)


def _head_solid(head: str, dk: float, k: float, d_shank: float,
                crown_r: float | None, raised_f: float | None,
                pan_corner_r: float | None = None, pan_dome_r: float | None = None):
    """The head solid, bearing face on z=0, occupying z in [0, k] (``raised`` extends to
    z = k + raised_f). (x=radius, z=axial) meridians are revolved about Z."""
    r = dk / 2.0
    if head == "cheese":
        if crown_r is not None:                                   # small 45-deg top-edge break
            c = crown_r
            profile = [(0.0, 0.0), (r, 0.0), (r, k - c), (r - c, k), (0.0, k)]
        else:
            profile = [(0.0, 0.0), (r, 0.0), (r, k), (0.0, k)]
        with BuildPart() as bp:
            with BuildSketch(Plane.XZ):
                Polygon(*profile, align=None)
            revolve(axis=Axis.Z, revolution_arc=360)
        return bp.part
    if head == "pan":
        arc = _pan_arc(dk, k, pan_corner_r, pan_dome_r)
        wall_top, top = arc.at(arc.start_deg), (arc.cx, k)
        side = [Edge.make_line((r, 0.0), wall_top),
                Edge.make_three_point_arc(wall_top, arc.at((arc.start_deg + 90.0) / 2.0), top)]
        with BuildPart() as bp:
            with BuildSketch(Plane.XZ):
                with BuildLine():
                    Polyline((0.0, k), (0.0, 0.0), (r, 0.0))
                    add(side)
                    if arc.cx > 0:                                # flat top back to the axis
                        Line(top, (0.0, k))
                make_face()
            revolve(axis=Axis.Z, revolution_arc=360)
        return bp.part
    # countersunk cone frustum: radius d_shank/2 at z=0 widening to dk/2 at the flush flat top z=k
    profile = [(0.0, 0.0), (d_shank / 2.0, 0.0), (r, k), (0.0, k)]
    with BuildPart() as bp:
        with BuildSketch(Plane.XZ):
            Polygon(*profile, align=None)
        revolve(axis=Axis.Z, revolution_arc=360)
        if head == "raised":
            add(_spherical_cap(r, k, raised_f))                   # raised lens on the cone top
    return bp.part


def _drive_cutter(drive: str, dk: float, drive_w: float, drive_t: float,
                  drive_m: float | None, top_z: float):
    """A cutter solid removed from the head top to form the drive. Its top sits ``_RECESS_EPS``
    above ``top_z`` so the rim cuts cleanly; the recess floor is flat at ``top_z - drive_t``."""
    top = top_z + _RECESS_EPS
    depth = drive_t + _RECESS_EPS
    if drive == "slot":
        span = dk + _SLOT_OVERHANG                                # edge-to-edge, past both rims
        with BuildPart() as cut:
            with Locations((0.0, 0.0, top)):
                # Slot runs along Y (drive_w in X), so it reads HORIZONTAL in the front/end view
                # (which looks down Z with X vertical on screen).
                Box(drive_w, span, depth, align=(Align.CENTER, Align.CENTER, Align.MAX))
        return cut.part
    # cross: a lofted tapered four-arm cutter, wide "+" at the surface converging toward the floor
    floor_m = drive_m * _CROSS_TAPER
    floor_w = drive_w * _CROSS_TAPER
    with BuildPart() as cut:
        with BuildSketch(Plane.XY.offset(top)):                   # full-size cross at the surface
            Rectangle(drive_m, drive_w)
            Rectangle(drive_w, drive_m)
        with BuildSketch(Plane.XY.offset(top - depth)):           # smaller cross at the floor
            Rectangle(floor_m, floor_w)
            Rectangle(floor_w, floor_m)
        loft()
    return cut.part


def slotted_screw(head: str, drive: str, dk: float, k: float, length: float, d_shank: float,
                  drive_w: float, drive_t: float, crown_r: float | None = None,
                  raised_f: float | None = None, drive_m: float | None = None,
                  tip_chamfer: float | None = None, cut_drive: bool = True,
                  pan_corner_r: float | None = None, pan_dome_r: float | None = None):
    """Slotted / cross-recess machine screw: a shaped ``head`` of diameter ``dk`` and height ``k``
    over a smooth shank of diameter ``d_shank`` and ``length`` (optional lead ``tip_chamfer``), with
    a ``drive`` recess of width ``drive_w`` and depth ``drive_t`` cut into the head top. ``head`` is
    "cheese" (cylinder, optional ``crown_r`` edge break), "pan", "countersunk"
    (flat cone frustum), or "raised" (cone + a ``raised_f`` spherical lens). ``drive`` is "slot"
    (one straight edge-to-edge slot) or "cross" (a representative tapered-pyramidal four-arm recess
    of overall span ``drive_m``). No through bore, no drawn thread.

    The pan head takes at most one radius: ``pan_dome_r`` for a dome over a cylindrical rim,
    ``pan_corner_r`` (or neither) for a flat top with a rounded corner over a tapered wall. See
    ``_pan_arc``.

    ``cut_drive=False`` returns the same screw with the recess left uncut, as the simplified
    views draw it (``slotted_screw_views``).
    """
    for name, val in (("dk", dk), ("k", k), ("length", length), ("d_shank", d_shank),
                      ("drive_w", drive_w), ("drive_t", drive_t)):
        if val <= 0:
            raise ValueError(f"slotted_screw: need {name} > 0, got {val}")
    if head not in _HEADS:
        raise ValueError(f"slotted_screw: head must be one of {_HEADS}, got {head!r}")
    if drive not in _DRIVES:
        raise ValueError(f"slotted_screw: drive must be one of {_DRIVES}, got {drive!r}")
    if d_shank >= dk:
        raise ValueError(
            f"slotted_screw: d_shank {d_shank} must be < head diameter {dk} "
            f"(the shank emerges from the head bearing face and is narrower than the head)")
    if head == "raised" and (raised_f is None or raised_f <= 0):
        raise ValueError(f"slotted_screw: raised head needs raised_f > 0, got {raised_f}")
    if crown_r is not None and head != "cheese":
        raise ValueError("slotted_screw: crown_r applies only to the cheese head")
    if head == "cheese" and crown_r is not None and not (0.0 < crown_r < min(dk / 2.0, k)):
        raise ValueError(
            f"slotted_screw: crown_r {crown_r} must be > 0 and < min(dk/2, k) = {min(dk / 2.0, k)}")
    if head != "pan" and (pan_corner_r is not None or pan_dome_r is not None):
        raise ValueError("slotted_screw: pan_corner_r and pan_dome_r apply only to the pan head")
    if pan_corner_r is not None and pan_dome_r is not None:
        raise ValueError(
            "slotted_screw: give pan_corner_r (flat top) or pan_dome_r (domed top), not both")
    for name, val in (("pan_corner_r", pan_corner_r), ("pan_dome_r", pan_dome_r)):
        if val is not None and val <= 0:
            raise ValueError(f"slotted_screw: need {name} > 0, got {val}")
    if pan_dome_r is not None and pan_dome_r < dk / 2.0:
        raise ValueError(
            f"slotted_screw: pan_dome_r {pan_dome_r} must be >= dk/2 = {dk / 2.0} "
            f"(a dome centred on the axis cannot span the head otherwise)")
    if head == "pan":
        arc = _pan_arc(dk, k, pan_corner_r, pan_dome_r)
        if pan_dome_r is None and arc.cx <= 0:
            raise ValueError(
                f"slotted_screw: pan corner radius {arc.radius} leaves no flat top on a head of "
                f"dk {dk}, k {k}")
        wall_h = arc.at(arc.start_deg)[1]
        if wall_h < _PAN_MIN_WALL_MM:
            raise ValueError(
                f"slotted_screw: pan radius {arc.radius} leaves a side wall of {wall_h:.3f} "
                f"(needs >= {_PAN_MIN_WALL_MM}) on a head of dk {dk}, k {k}")
    if drive == "cross":
        if drive_m is None or drive_m <= 0:
            raise ValueError(f"slotted_screw: cross drive needs drive_m > 0, got {drive_m}")
        # drive_m may reach dk (the cross arms touch the head rim) for the representative recess;
        # drive_w < drive_m keeps the arms finite and the net solids()==1 guard backstops manifoldness.
        if drive_m > dk:
            raise ValueError(
                f"slotted_screw: cross drive_m {drive_m} must be <= head diameter {dk}")
        if drive_w >= drive_m:
            raise ValueError(
                f"slotted_screw: cross drive_w {drive_w} must be < drive_m {drive_m} "
                f"(the arm is narrower than the overall cross span)")
    elif drive_w >= dk:
        raise ValueError(f"slotted_screw: slot drive_w {drive_w} must be < head diameter {dk}")
    top_z = k + raised_f if head == "raised" else k              # head's maximum-Z plane
    if drive_t >= top_z - _MIN_FLOOR_MM:
        raise ValueError(
            f"slotted_screw: drive_t {drive_t} leaves too thin a head floor below the recess "
            f"(needs drive_t < head top {top_z} - {_MIN_FLOOR_MM} = {top_z - _MIN_FLOOR_MM})")

    shank = _screw_shank(d_shank, length, tip_chamfer)            # z in [-length, 0], validates chamfer
    head_solid = _head_solid(head, dk, k, d_shank, crown_r, raised_f, pan_corner_r, pan_dome_r)
    cutter = _drive_cutter(drive, dk, drive_w, drive_t, drive_m, top_z)
    with BuildPart() as bp:
        add(head_solid)                                          # head z in [0, top_z]
        add(shank)                                               # shares the z=0 face -> fuses
        if cut_drive:
            add(cutter, mode=Mode.SUBTRACT)                      # slot / cross recess from the top
    part = bp.part
    # After the cut: it splits a tangent ring the slot reaches, and one piece then loses the flag.
    _hide_tangent_edges(part)
    if part.volume <= 0:                                         # net guard (not is_valid -- sewn-shell)
        raise ValueError("slotted_screw: produced an empty solid")
    if len(part.solids()) != 1:                                  # head and shank must FUSE, not touch
        raise ValueError("slotted_screw: head and shank did not fuse into a single solid")
    return part


def _cross_line_z(head: str, dk: float, k: float, drive_t: float, x: float,
                  raised_f: float | None, pan_corner_r: float | None,
                  pan_dome_r: float | None) -> tuple[float, float]:
    """Where a side-view cross line at distance ``x`` from the axis starts and ends (z)."""
    if head == "countersunk":                                     # Table 1 row 9: whole head
        return 0.0, k
    if head == "raised":                                          # row 7: across the lens only
        sphere_r, z_c = _cap_sphere(dk / 2.0, k, raised_f)
        return k, z_c + math.sqrt(sphere_r ** 2 - x ** 2)
    top = _pan_arc(dk, k, pan_corner_r, pan_dome_r).top_z(x) if head == "pan" else k
    return top - drive_t, top                                     # row 5: recess depth


def slotted_screw_views(**shape) -> SimplifiedViews:
    """Both views of the screw in ISO 6410-3:2021 simplified form (Table 1 rows 4 to 9).

    ``shape`` takes the ``slotted_screw`` keyword arguments. Both views project the screw with
    the recess uncut and without ``crown_r`` or ``tip_chamfer`` (clause 4.1: no chamfers, no
    screw-end shape). The head view carries the drive mark. A slot draws nothing in the side
    view; a cross draws two lines parallel to the axis at ``+-drive_m / 4``. The data gives no
    thread length, so the thread runs over the whole shank."""
    part = slotted_screw(**{**shape, "crown_r": None, "tip_chamfer": None, "cut_drive": False})
    symbols = ()
    if shape["drive"] == "cross":
        x = _CROSS_LINE_OFFSET * shape["drive_m"]
        z_low, z_high = _cross_line_z(
            shape["head"], shape["dk"], shape["k"], shape["drive_t"], x, shape.get("raised_f"),
            shape.get("pan_corner_r"), shape.get("pan_dome_r"))
        symbols = tuple(side_segment(z_low, side * x, z_high, side * x) for side in (1.0, -1.0))
    thread = ThreadRun(z_from=-shape["length"], z_to=0.0, radius=shape["d_shank"] / 2.0)
    return SimplifiedViews(front_part=part, side_part=part,
                           front_mark=DriveMark(shape["drive"], shape["dk"]),
                           side_symbols=symbols, side_threads=(thread,))
