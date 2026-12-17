"""Project a 3D Part to a two-view (front + side) monochrome SVG technical drawing."""
import math
from dataclasses import dataclass

from build123d import ExportSVG, Face, LineType, Location, Polyline, Unit, Wire

from catalog.drive_marks import mark_outlines, mark_polygons
from catalog.views import SimplifiedViews, ThreadRun, side_segment

# --- Line style, in printed dots ---
#
# The app scales every drawing into the same small image slot on the label, but
# the drawings span 21mm to 129mm in their own coordinates, so a width fixed in
# drawing units reaches the paper at wildly different widths: the 0.5mm this
# catalog used landed anywhere between 0.5 and 3.1 dots at 360dpi. The widths
# below are therefore a target on the PAPER, converted back into drawing units
# per drawing through its own extent, so every drawing prints the same.
#
# The values keep the 5:4:3 ratio of the 0.5/0.4/0.3mm they replace. They started
# at 1.5/1.2/0.9, which is what that scheme printed at the median drawing, and
# were then settled on tape: a strip carrying din125, din127, din316, din7991 and
# din936 at 1.5, 2.0, 2.5 and 3.0 dots showed the first two too thin to hold every
# line, and both 2.5 and 3.0 clean. 2.5 wins the tie because ink costs detail —
# rasterised into the slot at 360dpi, going from 2.5 to 3.0 dots closes 5.9% of
# the white enclosed by the outlines (24582 to 23121 px across the five drawings)
# for no gain in what survives the printer.
#
# Regenerate the test with catalog/qa/print_test_variants.py before changing these.
#
# All layers are pure black: the label printer is monochrome, so a gray would only
# dither. Hidden and center lines stay apart by dash pattern and weight.
PRINT_DPI = 360
_DOT_MM = 25.4 / PRINT_DPI

# The reference image slot: what `calculateOptimalImageSize()` in
# src/lib/utils/label-constraint-solver.ts hands a drawing on the app's DEFAULT
# label — 12mm tape, 35mm long, no QR code. Height is `printableHeight`
# (12 − 2 × 1mm margin); width is `printableWidth − max(15, printableWidth × 0.6)
# − 1mm` = 31 − 18.6 − 1. The app fits the drawing into that box CONTAIN-style, so
# the weights below are solved against `min(slotW/w, slotH/h)`, not against a
# single dimension: the slot is not square, and assuming it was made the printed
# width depend on whether a drawing happened to be portrait or landscape.
#
# Other label lengths give a wider slot (22.1mm at 70mm, 32.6mm at 100mm), so a
# drawing reproduced there is larger and its lines print proportionally thicker —
# the same behaviour as any illustration scaled up. Uniformity is a promise ACROSS
# DRAWINGS at one label size, not across label sizes. With the QR code on a 35mm
# label the slot collapses to 4mm and everything prints sub-dot; that is a layout
# problem (a 57-dot drawing), not something a line width can fix.
LABEL_SLOT_W_MM = 11.4
LABEL_SLOT_H_MM = 10.0

VISIBLE_DOTS = 2.5
HIDDEN_DOTS = 2.0
CENTER_DOTS = 1.5

HIDDEN_COLOR = (0, 0, 0)
CENTERLINE_COLOR = (0, 0, 0)
SOLID_COLOR = (0, 0, 0)
THREAD_COLOR = (0, 0, 0)

# 0.15 d is a proportion read off the ISO 6410-3 Table 1 figures; on all 19 batch A drawings the
# floor (centre to centre) or a set screw's 3.97-dot cap decides. A whole-dot floor of 4.0 put the
# line on the outline's dot phase: at some positions a 1.5-dot line printed as thick as the outline.
THREAD_INSET_RATIO = 0.15
THREAD_MIN_INSET_DOTS = 4.5


# Centre-line lengths in printed dots, measured 2026-12-15: a 4 mm gap ran the head view's centre
# line into the side-view axis on 71 of 125 drawings; a 3-dot head stub prints as a 1-2 dot bump
# (reads as a defect), 6 dots shrink din7991 1.35% below the old 8%/4 mm rule. The print test
# settles the stub and the 3-dot side axis, which leaves a 2.5-dot nub past the bar of edge-on
# washers (din988).
CENTER_OVERHANG_DOTS = 3.0  # side-view axis at both ends; the cross of a plain head view
HEAD_STUB_DOTS = 5.0  # the four head-view stubs of a simplified drawing, from the outline
# Between the geometric ends of the facing centre lines; their round caps print 0.75 dot into
# it from each side, so about 4.5 dots of white show.
VIEW_CLEARANCE_DOTS = 6.0

_PEN_SOLVE_TOLERANCE_MM = 1e-9
_PEN_SOLVE_MAX_STEPS = 50

# Chain-line pattern for the symmetry axes, in printed dots like the weights, so
# the axes read the same on every drawing. These are what the previous absolute
# 6.35/1.27/1.27mm pattern printed at the median drawing.
#
# Not tied to the line width, the way the exporter and ISO 128 express dash
# lengths: that is right for a full-size sheet where the width is chosen once per
# drawing group, but here the width is a printer setting being tuned, and a
# thicker pen would stretch the dashes until a small drawing's whole arm was
# shorter than one long dash (measured: raising the pen from 0.2 to 0.3mm
# collapsed 69 of 125 axes into a solid line, which reads as an edge, not an axis).
# The dashes are emitted as geometry (see _chain_dashes), not a stroke-dasharray.
_CENTER_LONG_DOTS = 18.5
_CENTER_SHORT_DOTS = 3.7
_CENTER_DASH_GAP_DOTS = 3.7

# No margin: the view box hugs the drawing, so the whole image slot on the label
# is drawing. Whitespace around it belongs to whoever places the image — the label
# layout already spaces the image from the text — and a margin baked in here would
# also shrink the drawing, since the app scales the whole box into a fixed slot.
# The exporter still pads by half a line width (fit_to_stroke) so the outermost
# stroke is not clipped in half.
_MARGIN_MM = 0.0

_AXIS_ORIGIN = (0, 0, 0)

_SEGMENTS = 72  # per-edge discretization before simplification

# Every edge is sampled at _SEGMENTS points and then simplified back down, because
# the sampler cannot tell a straight edge from a curved one: without this a hex
# outline stored each of its straight sides as 73 points, and din472.svg reached
# 1.15MB against 4KB for the raster it replaces. The tolerance is a fraction of
# the drawing's own extent, so it means the same thing on a 21mm washer and a
# 130mm bolt: about 1/12 of a printer dot once the drawing is fitted to the label,
# and still invisible at the magnification the contact sheet uses.
_CHORD_TOLERANCE_FRAC = 1 / 2000

_HEAD_D_REL_TOLERANCE = 1e-3
_HEAD_D_MIN_TOLERANCE_MM = 0.01


def dots_to_drawing_mm(dots: float, visible_weight_mm: float) -> float:
    """Length in drawing units that prints as `dots`, given that drawing's pen.

    `visible_weight_mm` already encodes the drawing's scale into the slot, since
    it was solved to print as VISIBLE_DOTS, so everything else follows from it.
    """
    return dots * visible_weight_mm / VISIBLE_DOTS


def _pen_for_extent(width_mm: float, height_mm: float) -> float:
    """Unrounded visible pen that prints VISIBLE_DOTS for a drawing of the given size.

    The app fits the drawing into the slot contain-style, so the binding axis is
    whichever of `slotW/w` and `slotH/h` is smaller — solve both and take the
    thicker pen. The exported view box is the geometry plus (because ExportSVG
    fits the box to the strokes) one visible line width in each direction, hence
    the `slot − target` in the denominator rather than plain `slot`.
    """
    target = VISIBLE_DOTS * _DOT_MM
    return max(
        target * width_mm / (LABEL_SLOT_W_MM - target),
        target * height_mm / (LABEL_SLOT_H_MM - target),
    )


def _weights_for_geometry(width_mm: float, height_mm: float) -> tuple[float, float, float]:
    """Visible, hidden and centerline weights for a drawing of the given size."""
    visible = round(_pen_for_extent(width_mm, height_mm), 4)
    hidden = round(visible * HIDDEN_DOTS / VISIBLE_DOTS, 4)
    center = round(visible * CENTER_DOTS / VISIBLE_DOTS, 4)
    return visible, hidden, center


def _solve_visible_pen(extent) -> tuple[float, int]:
    """Unrounded visible pen of a drawing whose `extent(pen)` -> (w, h) holds lengths in dots.

    A dot's length in drawing units depends on the pen, and the pen on the extent, so the pair
    is solved by fixed-point iteration from the extent without dot lengths. Returns the pen and
    the number of steps; raises if it has not converged in _PEN_SOLVE_MAX_STEPS steps, which
    with today's dot lengths happens only when they alone outgrow the slot.
    """
    pen = _pen_for_extent(*extent(0.0))
    for step in range(1, _PEN_SOLVE_MAX_STEPS + 1):
        next_pen = _pen_for_extent(*extent(pen))
        if abs(next_pen - pen) < _PEN_SOLVE_TOLERANCE_MM:
            return next_pen, step
        pen = next_pen
    raise ValueError(f"pen solve did not converge in {_PEN_SOLVE_MAX_STEPS} steps")


@dataclass(frozen=True)
class _Layout:
    front_ext: float  # how far the head view's centre lines reach past its outline
    side_ext: float  # how far the side-view axis reaches past its outline
    gap: float  # from the head view's outline to the side view's outline
    width: float
    height: float


def _layout(front_bbox, side_bbox, front_dots: float, visible_weight_mm: float) -> _Layout:
    """Centre-line lengths, view gap and total extent of a drawing drawn with the given pen."""
    front_ext = dots_to_drawing_mm(front_dots, visible_weight_mm)
    side_ext = dots_to_drawing_mm(CENTER_OVERHANG_DOTS, visible_weight_mm)
    gap = front_ext + side_ext + dots_to_drawing_mm(VIEW_CLEARANCE_DOTS, visible_weight_mm)
    width = (front_ext + (front_bbox[2] - front_bbox[0]) + gap
             + (side_bbox[2] - side_bbox[0]) + side_ext)
    height = max(front_bbox[3] + front_ext, side_bbox[3]) - min(front_bbox[1] - front_ext,
                                                                 side_bbox[1])
    return _Layout(front_ext, side_ext, gap, width, height)


def _simplify(points, tolerance):
    """Drop sampled points that lie within `tolerance` of the chord they sit on.

    Ramer-Douglas-Peucker. A straight edge collapses to its two endpoints; an arc
    keeps only as many points as the tolerance needs.
    """
    if len(points) < 3 or tolerance <= 0:
        return points

    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        if last <= first + 1:
            continue
        ax, ay = points[first][0], points[first][1]
        dx = points[last][0] - ax
        dy = points[last][1] - ay
        chord = math.hypot(dx, dy)
        worst, worst_at = -1.0, -1
        for i in range(first + 1, last):
            px, py = points[i][0], points[i][1]
            if chord == 0:  # closed edge: the chord degenerates to a point
                deviation = math.hypot(px - ax, py - ay)
            else:
                deviation = abs((px - ax) * dy - (py - ay) * dx) / chord
            if deviation > worst:
                worst, worst_at = deviation, i
        if worst > tolerance:
            keep[worst_at] = True
            stack.append((first, worst_at))
            stack.append((worst_at, last))
    return [p for p, k in zip(points, keep) if k]


def _to_polylines(edges, tolerance=0.0, n=_SEGMENTS):
    """Discretize edges into polylines to avoid ExportSVG's closed-ellipse assert."""
    out = []
    for e in edges:
        pts = []
        for i in range(n + 1):
            p = e @ (i / n)
            v = (round(p.X, 4), round(p.Y, 4), round(p.Z, 4))
            if not pts or v != pts[-1]:
                pts.append(v)
        pts = _simplify(pts, tolerance)
        if len(pts) >= 2:
            out.append(Polyline(*pts))
    return out


@dataclass(frozen=True)
class CameraPreset:
    front_origin: tuple
    front_up: tuple
    side_origin: tuple
    side_up: tuple


# For a part whose main axis is Z:
#   front = look down the axis (face view: hex/ring outline + bore),
#   side  = look along -Y (profile view: thickness + hidden bore).
# Both views use X as the vertical axis, so the front and side views share the
# same height — the orthographic-projection alignment rule. It is invisible on
# axisymmetric parts (X == Y == diameter) but matters for rectangular ones: a
# taper washer's length axis (X) then reads at true height in BOTH views, and
# its wedge profile stays visible in the side view (which looks along Y).
DEFAULT_AXIS_Z = CameraPreset(
    front_origin=(0, 0, 1000),
    front_up=(1, 0, 0),   # X up: shared with the side view (height alignment)
    side_origin=(0, -1000, 0),
    side_up=(1, 0, 0),   # standing: length/diameter vertical, thickness horizontal
)

# Nuts share the washer camera geometry: look down the axis for the hex face view,
# look along -Y for the profile, X vertical in both so the two views are height-aligned
# (the orthographic-projection rule). The hex is oriented vertex-up by the generator, so
# no preset change is needed beyond reusing these axes — NUT_PRESET is intentionally the
# same object as DEFAULT_AXIS_Z today. It exists as the seam to diverge later: when a
# non-axisymmetric nut family arrives (e.g. a square nut) this can point at its own preset.
NUT_PRESET = DEFAULT_AXIS_Z


def preset_for_hardware_type(hardware_type: str) -> CameraPreset:
    """Camera preset selected by hardware type. Nuts use NUT_PRESET; everything else the default."""
    return NUT_PRESET if hardware_type == "nut" else DEFAULT_AXIS_Z


def _centerline_coords(bbox, ext, cross):
    """Endpoint pairs for the symmetry axes of a view.

    bbox is (xmin, ymin, xmax, ymax). Each axis is emitted as two half-lines
    running from the view's own center outward (overhanging the outline by
    ``ext``), with the center as the first point of every pair. Because the
    dash pattern begins at that first point, a long dash always starts at the
    crossing and the two arms mirror each other — the ISO 128 rule that
    centerlines meet on dashes, not gaps. The horizontal (rotation) axis is
    always drawn; ``cross`` adds the vertical axis a circular face view needs.
    """
    xmin, ymin, xmax, ymax = bbox
    cx, cy = (xmin + xmax) / 2.0, (ymin + ymax) / 2.0
    coords = [((cx, cy), (xmin - ext, cy)), ((cx, cy), (xmax + ext, cy))]
    if cross:
        coords += [((cx, cy), (cx, ymin - ext)), ((cx, cy), (cx, ymax + ext))]
    return coords


def _chain_dashes(start, end, visible_weight_mm):
    """Dash segments of one centerline arm, beginning and ending on a long dash.

    ISO 128 wants a chain line to start and finish with a long dash, never in a
    gap. A stroke-dasharray cannot promise that: the pattern runs until the line
    ends, wherever that falls, which left some arms stopping in a gap — visible as
    an axis that fades out short of its tip, and as an empty band at the edge of
    the image (the view box follows the geometry, which does reach the tip).

    So the dashes are emitted as geometry. The arm keeps the exact length it was
    given — the overhang past the outline stays consistent across the drawing —
    and the pattern is stretched to land on it, which is what a drafter does with
    the linetype scale.

    An arm shorter than one long dash becomes a single solid stroke, and only
    then: rounding the repeat count without a floor let arms up to 1.8 long
    dashes collapse as well, which drew 338 of the catalogue's 750 axes as one
    continuous line — the wrong line type, reading as an edge rather than an
    axis. Forcing the chain on costs rhythm instead: an arm just over one long
    dash squeezes a full period into it, so its dashes run as little as 0.4 of
    nominal. A finer chain is a far smaller lie than a solid line.
    """
    (x0, y0), (x1, y1) = start, end
    length = math.hypot(x1 - x0, y1 - y0)
    if length <= 0:
        return []

    long_dash = dots_to_drawing_mm(_CENTER_LONG_DOTS, visible_weight_mm)
    short_dash = dots_to_drawing_mm(_CENTER_SHORT_DOTS, visible_weight_mm)
    gap = dots_to_drawing_mm(_CENTER_DASH_GAP_DOTS, visible_weight_mm)
    period = long_dash + gap + short_dash + gap

    if length < long_dash:
        return [(start, end)]
    repeats = max(1, round((length - long_dash) / period))
    fit = length / (repeats * period + long_dash)
    long_dash, short_dash, gap = long_dash * fit, short_dash * fit, gap * fit

    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    point_at = lambda t: (x0 + ux * t, y0 + uy * t)  # noqa: E731 - local shorthand

    segments = []
    at = 0.0
    for _ in range(repeats):
        segments.append((point_at(at), point_at(at + long_dash)))
        at += long_dash + gap
        segments.append((point_at(at), point_at(at + short_dash)))
        at += short_dash + gap
    segments.append((point_at(at), point_at(length)))
    return segments


def _edges_bbox(edges):
    """Combined (xmin, ymin, xmax, ymax) of projected 2D edges."""
    xs_min = ys_min = float("inf")
    xs_max = ys_max = float("-inf")
    for e in edges:
        bb = e.bounding_box()
        xs_min, ys_min = min(xs_min, bb.min.X), min(ys_min, bb.min.Y)
        xs_max, ys_max = max(xs_max, bb.max.X), max(ys_max, bb.max.Y)
    if xs_min == float("inf"):
        raise ValueError("no edges to bound (empty projection)")
    return xs_min, ys_min, xs_max, ys_max


def _head_view_stubs(bbox, ext):
    """The symmetry axes of a head view, drawn only outside its outline: four stubs from the
    outline outward by ``ext``, so no centre line crosses the drive mark."""
    xmin, ymin, xmax, ymax = bbox
    cx, cy = (xmin + xmax) / 2.0, (ymin + ymax) / 2.0
    return [((xmin, cy), (xmin - ext, cy)), ((xmax, cy), (xmax + ext, cy)),
            ((cx, ymin), (cx, ymin - ext)), ((cx, ymax), (cx, ymax + ext))]


def _filled(polygons):
    return [Face(Wire.make_polygon([(x, y, 0) for x, y in pts], close=True)) for pts in polygons]


def _stroked(outlines):
    return [Polyline(*[(x, y, 0) for x, y in pts], close=True) for pts in outlines]


def _check_mark_fits_head(mark, head_bbox) -> None:
    width = head_bbox[2] - head_bbox[0]
    tolerance = max(_HEAD_D_REL_TOLERANCE * mark.head_d, _HEAD_D_MIN_TOLERANCE_MM)
    if abs(width - mark.head_d) > tolerance:
        raise ValueError(
            f"drive mark head_d {mark.head_d} does not match the drawn head view width {width:.4f}")


def _thread_lines(runs: tuple[ThreadRun, ...], visible_weight: float, dx: float):
    """Two side-view lines per run, parallel to the axis and inset from its outline."""
    floor = dots_to_drawing_mm(THREAD_MIN_INSET_DOTS, visible_weight)
    lines = []
    for run in runs:
        inset = max(THREAD_INSET_RATIO * 2.0 * run.radius, floor)
        if run.max_inset is not None:
            inset = min(inset, run.max_inset)
        x = run.radius - inset
        if x <= 0:
            raise ValueError(
                f"thread inset {inset:.4f} reaches the axis of a run of radius {run.radius}")
        for side in (1.0, -1.0):
            a, b = side_segment(run.z_from, side * x, run.z_to, side * x)
            lines.append(Polyline((a[0] + dx, a[1], 0), (b[0] + dx, b[1], 0)))
    return lines


def render_two_views(part, preset: CameraPreset, out_path: str,
                     views: SimplifiedViews | None = None,
                     thread_dots: float | None = None) -> None:
    """Project `part` into a front and a side view and write them as one SVG.

    With `views` the drawing follows ISO 6410-3 (simplified representation): each view
    projects its own part without hidden edges, the head view carries the drive mark (a filled
    shape on the `Solid` layer or an outline on `Visible`, sized for a head of the drawn width)
    and centre-line stubs outside its outline, and the side view adds `views.side_symbols`.
    With `thread_dots` as well, each of `views.side_threads` adds two thread lines on a `Thread`
    layer drawn with a pen of that many printed dots; without it no `Thread` layer is written.
    Without `views` the projection is unchanged.
    """
    # Aimed at the axis origin the side frame is exactly u = -z, v = x. build123d 0.11.1 aims at
    # the part's centre by default and tilts the view: a 36 mm cheese-head screw projected 36.11.
    look_at = _AXIS_ORIGIN if views is not None else None
    front_part = views.front_part if views is not None else part
    side_part = views.side_part if views is not None else part
    v_front, h_front = front_part.project_to_viewport(
        viewport_origin=preset.front_origin, viewport_up=preset.front_up, look_at=look_at
    )
    v_side, h_side = side_part.project_to_viewport(
        viewport_origin=preset.side_origin, viewport_up=preset.side_up, look_at=look_at
    )
    if views is not None:
        h_front, h_side = [], []

    front_bbox = _edges_bbox(v_front + h_front)
    mark = views.front_mark if views is not None else None
    if mark is not None:
        _check_mark_fits_head(mark, front_bbox)
    side_bbox0 = _edges_bbox(v_side + h_side)

    # Centre-line lengths and the gap are in printed dots, so the pen is solved with them.
    front_dots = HEAD_STUB_DOTS if views is not None else CENTER_OVERHANG_DOTS

    def extent(pen):
        drawn = _layout(front_bbox, side_bbox0, front_dots, pen)
        return drawn.width, drawn.height

    pen, _ = _solve_visible_pen(extent)
    visible_weight, hidden_weight, center_weight = _weights_for_geometry(*extent(pen))
    layout = _layout(front_bbox, side_bbox0, front_dots, visible_weight)

    # Place the side view to the right of the front view, one gap away.
    dx = (front_bbox[2] + layout.gap) - side_bbox0[0]
    move = Location((dx, 0, 0))
    v_side = [move * e for e in v_side]
    h_side = [move * e for e in h_side]
    side_bbox = _edges_bbox(v_side + h_side)

    # Centerlines: a full cross on the circular face view, a single axis on the
    # profile view.
    #
    # Placement uses each view's bounding-box center as the symmetry center. That
    # is exact for the axisymmetric parts this catalog draws (washers); a future
    # non-symmetric family would need its axis passed in explicitly rather than
    # inferred from the bbox.
    if views is not None:
        center_coords = _head_view_stubs(front_bbox, layout.front_ext)
    else:
        center_coords = _centerline_coords(front_bbox, layout.front_ext, cross=True)
    center_coords += _centerline_coords(side_bbox, layout.side_ext, cross=False)
    geometry_width, geometry_height = layout.width, layout.height

    centerlines = [
        Polyline((a[0], a[1], 0), (b[0], b[1], 0))
        for start, end in center_coords
        for a, b in _chain_dashes(start, end, visible_weight)
    ]

    # 3 decimals is a micron of drawing, two orders finer than the simplification
    # tolerance below, and it costs a quarter of the file size of 4.
    exporter = ExportSVG(unit=Unit.MM, precision=3, margin=_MARGIN_MM)
    exporter.add_layer("Visible", line_weight=visible_weight, line_type=LineType.CONTINUOUS)
    if views is None:
        exporter.add_layer(
            "Hidden", line_color=HIDDEN_COLOR, line_weight=hidden_weight,
            line_type=LineType.ISO_DASH,  # dash scales with the weight, so it is uniform too
        )
    exporter.add_layer(
        "Center", line_color=CENTERLINE_COLOR, line_weight=center_weight,
        line_type=LineType.CONTINUOUS,  # the chain pattern is geometry, not a dasharray
    )
    chord_tolerance = max(geometry_width, geometry_height) * _CHORD_TOLERANCE_FRAC
    side_symbols = [] if views is None else [
        Polyline((a[0] + dx, a[1], 0), (b[0] + dx, b[1], 0)) for a, b in views.side_symbols
    ]
    dot = dots_to_drawing_mm(1.0, visible_weight)
    outlines = _stroked(mark_outlines(mark, dot)) if mark is not None else []
    polygons = mark_polygons(mark, dot) if mark is not None else ()
    exporter.add_shape(_to_polylines(v_front + v_side, chord_tolerance) + side_symbols + outlines,
                       layer="Visible")
    if views is None:
        exporter.add_shape(_to_polylines(h_front + h_side, chord_tolerance), layer="Hidden")
    exporter.add_shape(centerlines, layer="Center")
    if polygons:
        exporter.add_layer("Solid", fill_color=SOLID_COLOR, line_color=None)
        exporter.add_shape(_filled(polygons), layer="Solid")
    threads = views.side_threads if views is not None and thread_dots is not None else ()
    if threads:
        exporter.add_layer(
            "Thread", line_color=THREAD_COLOR,
            line_weight=dots_to_drawing_mm(thread_dots, visible_weight),
            line_type=LineType.CONTINUOUS,
        )
        exporter.add_shape(_thread_lines(threads, visible_weight, dx), layer="Thread")
    exporter.write(out_path)
