"""Hex-socket set screw (grub screw) family generator (DIN 913/914/915/916, ISO 4026-4029).

A headless smooth cylinder (envelope-only, no drawn thread) with a BLIND hex socket in the top
(+Z) end and a point feature at the bottom (-Z) end. The four standards differ only by the point,
so ``point`` selects the tip silhouette: ``"flat"`` (din913), ``"cone"`` (din914), ``"dog"``
(din915), ``"cup"`` (din916). Modelled axis-along-Z: the body sits z in [0, length]; under the
default camera the front view is the hex-socket end view and the side view is the horizontal
cylinder+point elevation.

The body + point is one revolve of a point-specific outer meridian in the XZ plane (the same
deterministic technique as ``_screw_shank`` — no fragile edge selection); ``cup`` expresses its
annular rim + conical recess directly in that meridian, so every point is one revolve + one hex
socket subtract. The hex-socket cut is the same idiom as ``socket_screw`` but is reimplemented
here, so the generator depends on no other model module. The catalog draws both views in
ISO 6410-3 simplified form (``set_screw_views``, with the shared ``catalog.views`` helpers).
"""
import math

from build123d import (
    BuildPart, BuildSketch, Polygon, RegularPolygon, Plane, Axis, Mode, revolve, extrude,
)

from catalog.drive_marks import DriveMark
from catalog.views import SimplifiedViews, ThreadRun, side_segment, socket_pocket

_MIN_WALL_MM = 0.1               # local min wall (self-contained generator)
_MIN_CORE_MM = 0.1               # min axial solid core between the socket floor and the point
_POINTS = ("flat", "cone", "dog", "cup")
_RECESS_EPS = 0.05               # socket cutter overshoot above the top face for a clean rim cut


def set_screw(d: float, length: float, socket_af: float, socket_depth: float, point: str,
              point_h: float | None = None, point_d: float | None = None,
              tip_chamfer: float | None = None, cut_drive: bool = True):
    """Headless hex-socket set screw: cylinder of diameter ``d`` and ``length`` with a blind hex
    socket (across-flats ``socket_af``, depth ``socket_depth``) in the top face and a ``point`` at
    the bottom. ``point``: "flat" (optional 45-degree ``tip_chamfer`` edge break), "cone" (tapers
    to a flat tip of diameter ``point_d`` over axial ``point_h``), "dog" (a cylindrical pilot of
    diameter ``point_d`` and length ``point_h``), or "cup" (a conical recess of mouth diameter
    ``point_d`` and depth ``point_h``, leaving an annular rim). No drawn thread.

    ``cut_drive=False`` returns the same screw with the socket left uncut, after the same
    validation.
    """
    for name, val in (("d", d), ("length", length), ("socket_af", socket_af),
                      ("socket_depth", socket_depth)):
        if val <= 0:
            raise ValueError(f"set_screw: need {name} > 0, got {val}")
    if point not in _POINTS:
        raise ValueError(f"set_screw: point must be one of {_POINTS}, got {point!r}")
    if socket_af / math.sqrt(3.0) >= d / 2.0 - _MIN_WALL_MM:
        raise ValueError(
            f"set_screw: hex socket across-flats {socket_af} (corner radius "
            f"{socket_af / math.sqrt(3.0):.3f}) leaves too thin a wall vs body radius {d / 2.0} "
            f"(needs corner < d/2 - {_MIN_WALL_MM} mm)")

    shaped = point in ("cone", "dog", "cup")
    if shaped:
        if point_h is None or point_d is None or point_h <= 0 or point_d <= 0:
            raise ValueError(
                f"set_screw: {point} point needs point_h > 0 and point_d > 0, "
                f"got point_h={point_h}, point_d={point_d}")
        if point_d >= d:
            raise ValueError(f"set_screw: point_d {point_d} must be < body d {d}")
        if point_h >= length:
            raise ValueError(f"set_screw: point_h {point_h} must be < length {length}")
    if point != "flat" and tip_chamfer is not None:
        raise ValueError("set_screw: tip_chamfer applies only to the flat point")
    if tip_chamfer is not None and not (0.0 < tip_chamfer < d / 2.0 and tip_chamfer < length):
        raise ValueError(
            f"set_screw: tip_chamfer {tip_chamfer} must be > 0 and < d/2 and < length")

    point_h_eff = point_h if shaped else 0.0
    if socket_depth >= length - point_h_eff - _MIN_CORE_MM:
        raise ValueError(
            f"set_screw: socket_depth {socket_depth} leaves too thin a solid core between the "
            f"socket floor and the point (needs socket_depth < length - point-height - "
            f"{_MIN_CORE_MM} = {length - point_h_eff - _MIN_CORE_MM})")

    r = d / 2.0
    # Outer meridian in XZ (x=radius, z=axial): body z in [0, length], point at the z=0 end.
    if point == "cone":
        profile = [(0.0, length), (r, length), (r, point_h), (point_d / 2.0, 0.0), (0.0, 0.0)]
    elif point == "dog":
        profile = [(0.0, length), (r, length), (r, point_h),
                   (point_d / 2.0, point_h), (point_d / 2.0, 0.0), (0.0, 0.0)]
    elif point == "cup":                                     # rim at z=0, conical recess to apex
        profile = [(0.0, length), (r, length), (r, 0.0), (point_d / 2.0, 0.0), (0.0, point_h)]
    elif tip_chamfer is not None:                            # flat with a 45-degree edge break
        c = tip_chamfer
        profile = [(0.0, length), (r, length), (r, c), (r - c, 0.0), (0.0, 0.0)]
    else:                                                    # plain flat
        profile = [(0.0, length), (r, length), (r, 0.0), (0.0, 0.0)]

    with BuildPart() as bp:
        with BuildSketch(Plane.XZ):
            Polygon(*profile, align=None)                    # explicit coords -> no auto-centring
        revolve(axis=Axis.Z, revolution_arc=360)             # body + point, one solid
        if cut_drive:
            with BuildSketch(Plane.XY.offset(length - socket_depth)):   # hex socket at its floor
                RegularPolygon(radius=socket_af / 2.0, side_count=6, major_radius=False)
            extrude(amount=socket_depth + _RECESS_EPS, mode=Mode.SUBTRACT)   # blind socket
    part = bp.part
    if part.volume <= 0:                                     # net guard (not is_valid — sewn-shell)
        raise ValueError("set_screw: produced an empty solid")
    if len(part.solids()) != 1:                             # must be a single fused solid
        raise ValueError("set_screw: produced more than one solid")
    return part


def set_screw_views(**shape) -> SimplifiedViews:
    """Both views of the set screw in ISO 6410-3:2021 simplified form (Table 1 rows 3 and 10).

    ``shape`` takes the ``set_screw`` keyword arguments. Both views project the screw with the
    socket uncut and without ``tip_chamfer``; the side view draws the socket as a pocket out to
    the hexagon corner. Cone and dog points keep their outline. A cup point is drawn as a square
    end with the recess as two lines from the mouth to the apex. The thread runs over the body,
    from the point end (the top of a cone or dog point) to the socket end, its line held
    halfway between the outline and the pocket flank at most."""
    shape = {**shape, "tip_chamfer": None}
    part = set_screw(**shape, cut_drive=False)
    r, flank = shape["d"] / 2.0, shape["socket_af"] / math.sqrt(3.0)
    symbols = socket_pocket(flank, shape["length"] - shape["socket_depth"],
                            lambda x: shape["length"])
    thread = ThreadRun(z_from=shape["point_h"] if shape["point"] in ("cone", "dog") else 0.0,
                       z_to=shape["length"], radius=r, max_inset=(r - flank) / 2.0)
    if shape["point"] == "cup":
        # The cup build above only validates the shape: its recess shows as the two lines.
        part = set_screw(**{**shape, "point": "flat", "point_h": None, "point_d": None},
                         cut_drive=False)
        mouth = shape["point_d"] / 2.0
        symbols += tuple(side_segment(0.0, side * mouth, shape["point_h"], 0.0)
                         for side in (1.0, -1.0))
    return SimplifiedViews(front_part=part, side_part=part,
                           front_mark=DriveMark("hex_socket", shape["d"]), side_symbols=symbols,
                           side_threads=(thread,))
