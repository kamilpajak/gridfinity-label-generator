import math
from pathlib import Path

import pytest


def test_render_two_views_writes_svg_with_all_layers(tmp_path: Path):
    from build123d import BuildPart, Cylinder, Mode
    from catalog.render import render_two_views, DEFAULT_AXIS_Z

    with BuildPart() as bp:
        Cylinder(radius=10, height=4)
        Cylinder(radius=4, height=4, mode=Mode.SUBTRACT)  # through hole
    part = bp.part

    out = tmp_path / "ring.svg"
    render_two_views(part, DEFAULT_AXIS_Z, str(out))

    text = out.read_text()
    assert out.exists()
    assert "Visible" in text and "Hidden" in text
    # Symmetry axes (engineering centerlines) are drawn on their own layer.
    assert "Center" in text
    # Two views => the drawing is wider than a single view of a 20mm-diameter ring.
    # Parse viewBox width and assert it exceeds one diameter.
    import re
    vb = re.search(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) [\d.]+"', text)
    assert vb is not None and float(vb.group(1)) > 20.0


def test_centerline_coords_cross_emits_four_half_axes_from_the_center():
    from catalog.render import _centerline_coords

    # A 20 x 10 box centered at (5, 5); ext overhang of 2.
    coords = _centerline_coords((-5.0, 0.0, 15.0, 10.0), ext=2.0, cross=True)

    # Each axis is two half-lines, so a cross is four segments, every one of them
    # starting at the center (5, 5) and running outward past the outline by ext.
    assert len(coords) == 4
    assert all(start == (5.0, 5.0) for start, _ in coords)
    ends = sorted(end for _, end in coords)
    assert ends == [(-7.0, 5.0), (5.0, -2.0), (5.0, 12.0), (17.0, 5.0)]


def test_centerline_coords_without_cross_emits_two_horizontal_half_axes():
    from catalog.render import _centerline_coords

    coords = _centerline_coords((-5.0, 0.0, 15.0, 10.0), ext=2.0, cross=False)
    assert len(coords) == 2
    assert all(start == (5.0, 5.0) for start, _ in coords)
    ends = sorted(end for _, end in coords)
    assert ends == [(-7.0, 5.0), (17.0, 5.0)]


def test_center_layer_holds_the_symmetry_axes_as_a_chain_of_drawn_dashes(tmp_path: Path):
    import xml.etree.ElementTree as ET
    from build123d import BuildPart, Cylinder, Mode
    from catalog.render import render_two_views, DEFAULT_AXIS_Z

    with BuildPart() as bp:
        Cylinder(radius=10, height=4)
        Cylinder(radius=4, height=4, mode=Mode.SUBTRACT)  # through hole
    out = tmp_path / "ring.svg"
    render_two_views(bp.part, DEFAULT_AXIS_Z, str(out))

    root = ET.fromstring(out.read_text())
    strip = lambda tag: tag.rsplit("}", 1)[-1]  # noqa: E731 - drop the SVG namespace
    center = next(
        g for g in root.iter() if strip(g.tag) == "g" and g.get("id") == "Center"
    )
    # The chain pattern is geometry, so that every arm can end on a dash; a
    # stroke-dasharray would run out wherever the arm happens to stop.
    assert center.get("stroke-dasharray") is None
    lines = [c for c in center if strip(c.tag) == "line"]
    # Six arms (face-view cross + profile rotation axis), each broken into dashes.
    assert len(lines) > 6


def test_chain_dashes_start_and_end_the_arm_on_a_dash():
    # ISO 128: a chain line begins and ends with a long dash, never in a gap.
    from catalog.render import _chain_dashes

    segments = _chain_dashes((0.0, 0.0), (45.0, 0.0), visible_weight_mm=1.0)

    assert segments[0][0] == pytest.approx((0.0, 0.0))
    assert segments[-1][1] == pytest.approx((45.0, 0.0))
    # long, short, long, short, ... long: an odd number of dashes.
    assert len(segments) % 2 == 1
    first_len = segments[0][1][0] - segments[0][0][0]
    second_len = segments[1][1][0] - segments[1][0][0]
    assert first_len > second_len  # long dash, then short
    assert segments[-1][1][0] - segments[-1][0][0] == pytest.approx(first_len)
    # dashes stay inside the arm and never overlap
    assert all(a[0] < b[0] for a, b in segments)
    assert all(segments[i][1][0] < segments[i + 1][0][0] for i in range(len(segments) - 1))


def test_chain_dashes_collapse_to_one_stroke_on_a_short_arm():
    # Too short for a full long dash: a solid stroke reads better than a fragment.
    from catalog.render import _chain_dashes

    segments = _chain_dashes((0.0, 0.0), (3.0, 0.0), visible_weight_mm=1.0)

    assert segments == [((0.0, 0.0), (3.0, 0.0))]


def _stroke_width(svg_text: str, layer: str) -> float:
    import re

    group = re.search(r'<g[^>]*id="%s"[^>]*>' % layer, svg_text).group(0)
    return float(re.search(r'stroke-width="([\d.]+)"', group).group(1))


def _view_box(svg_text: str) -> tuple[float, float]:
    import re

    w, h = (
        float(v)
        for v in re.search(
            r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) ([\d.]+)"', svg_text
        ).groups()
    )
    return w, h


# The reference slot, spelled out here rather than imported, so the test states
# what the app hands a drawing on its default 12x35mm label instead of repeating
# whatever the renderer currently believes: height = 12 - 2*1mm margin, width =
# 31 - max(15, 31*0.6) - 1 (calculateOptimalImageSize, label-constraint-solver.ts).
_SLOT_W_MM = 31.0 - max(15.0, 31.0 * 0.6) - 1.0
_SLOT_H_MM = 10.0
_DOT_MM = 25.4 / 360


def _printed_dots(svg_text: str, layer: str) -> float:
    """Width in printer dots that `layer` reaches on the reference label."""
    w, h = _view_box(svg_text)
    scale = min(_SLOT_W_MM / w, _SLOT_H_MM / h)  # the app fits contain-style
    return _stroke_width(svg_text, layer) * scale / _DOT_MM


def _ring_svg(radius: float, tmp_path: Path) -> str:
    from build123d import BuildPart, Cylinder, Mode

    from catalog.render import render_two_views, DEFAULT_AXIS_Z

    with BuildPart() as bp:
        Cylinder(radius=radius, height=radius / 2)
        Cylinder(radius=radius / 2, height=radius / 2, mode=Mode.SUBTRACT)
    out = tmp_path / f"ring{radius:g}.svg"
    render_two_views(bp.part, DEFAULT_AXIS_Z, str(out))
    return out.read_text()


def test_every_drawing_prints_the_same_line_widths(tmp_path: Path):
    # A drawing five times larger is scaled down five times harder to fit the same
    # slot, so its lines must be five times thicker in drawing units to land on the
    # paper at the same width. A width fixed in drawing units cannot do that.
    from catalog.render import CENTER_DOTS, HIDDEN_DOTS, VISIBLE_DOTS

    small = _ring_svg(6.0, tmp_path)
    large = _ring_svg(30.0, tmp_path)
    assert _stroke_width(large, "Visible") > 3 * _stroke_width(small, "Visible")

    for svg in (small, large):
        assert _printed_dots(svg, "Visible") == pytest.approx(VISIBLE_DOTS, abs=0.02)
        assert _printed_dots(svg, "Hidden") == pytest.approx(HIDDEN_DOTS, abs=0.02)
        assert _printed_dots(svg, "Center") == pytest.approx(CENTER_DOTS, abs=0.02)


def test_portrait_and_landscape_drawings_print_the_same_width(tmp_path: Path):
    # The slot is not square, so the drawing that binds on the slot's width and the
    # one that binds on its height must still meet on the paper. Sizing the pen from
    # the longer side alone silently made this pair differ by half again.
    from build123d import BuildPart, Cylinder, Mode

    from catalog.render import VISIBLE_DOTS, render_two_views, DEFAULT_AXIS_Z

    def svg_of(part, name):
        out = tmp_path / f"{name}.svg"
        render_two_views(part, DEFAULT_AXIS_Z, str(out))
        return out.read_text()

    # A wide, thin disc: the side view adds little width, so the drawing stays
    # close to square and binds on the slot's height.
    with BuildPart() as tall:
        Cylinder(radius=30, height=2)
        Cylinder(radius=10, height=2, mode=Mode.SUBTRACT)
    with BuildPart() as flat:
        Cylinder(radius=5, height=60)
        Cylinder(radius=2, height=60, mode=Mode.SUBTRACT)

    portrait = svg_of(tall.part, "portrait")
    landscape = svg_of(flat.part, "landscape")
    pw, ph = _view_box(portrait)
    lw, lh = _view_box(landscape)
    assert pw / ph < _SLOT_W_MM / _SLOT_H_MM < lw / lh  # they bind on opposite axes

    assert _printed_dots(portrait, "Visible") == pytest.approx(VISIBLE_DOTS, abs=0.02)
    assert _printed_dots(landscape, "Visible") == pytest.approx(VISIBLE_DOTS, abs=0.02)


def test_dash_patterns_print_the_same_whatever_the_drawing_size(tmp_path: Path):
    # Uniform weights are only half of a uniform look: an axis whose dashes scaled
    # with the drawing would read as a chain line on one and as dots on another.
    import re

    from catalog.render import (
        HIDDEN_DOTS,
        _CENTER_DASH_GAP_DOTS,
        _CENTER_LONG_DOTS,
        _CENTER_SHORT_DOTS,
    )

    # Worst case the fitter can stretch a long dash: it rounds the repeat count, so
    # an arm just below the rounding-up point carries half a period of surplus.
    period = _CENTER_LONG_DOTS + 2 * _CENTER_DASH_GAP_DOTS + _CENTER_SHORT_DOTS
    max_long_dots = _CENTER_LONG_DOTS * (1 + 0.5 * period / (_CENTER_LONG_DOTS + period))

    for svg in (_ring_svg(6.0, tmp_path), _ring_svg(30.0, tmp_path)):
        w, h = _view_box(svg)
        to_dots = min(_SLOT_W_MM / w, _SLOT_H_MM / h) / _DOT_MM

        hidden = re.search(r'<g[^>]*id="Hidden"[^>]*>', svg).group(0)
        dash = float(re.search(r'stroke-dasharray="([\d.]+)', hidden).group(1))
        assert dash * to_dots == pytest.approx(12 * HIDDEN_DOTS, abs=0.05)

        # Nothing may run past that bound. A longer segment means an arm collapsed
        # into a solid stroke, which reads as an edge rather than an axis; before
        # the repeat floor was added, arms up to 1.8 long dashes did exactly that.
        # Scope to the Center layer: simplified straight edges are <line> too.
        center = re.search(r'<g[^>]*id="Center"[^>]*>(.*?)</g>', svg, re.S).group(1)
        longest = max(
            math.hypot(
                float(m.group(3)) - float(m.group(1)),
                float(m.group(4)) - float(m.group(2)),
            )
            for m in re.finditer(
                r'x1="([-\d.]+)" y1="([-\d.]+)" x2="([-\d.]+)" y2="([-\d.]+)"', center
            )
        )
        assert longest * to_dots <= max_long_dots


def test_view_box_hugs_the_drawing_with_no_margin(tmp_path: Path):
    # Whitespace around the image belongs to whoever places it: the label layout
    # already spaces the image from the text, and padding baked in here would only
    # shrink the drawing inside the fixed slot.
    import re

    svg = _ring_svg(10.0, tmp_path)
    box_x, box_w = (
        float(v)
        for v in re.search(
            r'viewBox="([-\d.]+) [-\d.]+ ([\d.]+) [\d.]+"', svg
        ).groups()
    )
    xs = [
        float(m.group(1))
        for m in re.finditer(r"[ML] ([-\d.]+),[-\d.]+", svg)
    ] + [float(m.group(1)) for m in re.finditer(r'x[12]="([-\d.]+)"', svg)]

    # The only padding is the half line width ExportSVG adds at each side so the
    # outermost stroke is not clipped.
    stroke = float(
        re.search(r'stroke-width="([\d.]+)"', re.search(r'<g[^>]*id="Visible"[^>]*>', svg).group(0)).group(1)
    )
    assert min(xs) - box_x == pytest.approx(stroke / 2, abs=0.01)
    assert (box_x + box_w) - max(xs) == pytest.approx(stroke / 2, abs=0.01)


def test_centerlines_are_drawn_thinner_than_the_outline(tmp_path: Path):
    # A chain line crossing the whole drawing would compete with the outline if it
    # carried the same weight.
    from catalog.render import CENTER_DOTS, VISIBLE_DOTS

    assert CENTER_DOTS < VISIBLE_DOTS
    svg = _ring_svg(10.0, tmp_path)
    assert _stroke_width(svg, "Center") < _stroke_width(svg, "Visible")


def test_every_layer_is_pure_black(tmp_path: Path):
    # The label printer is monochrome, so a gray hidden line would only dither.
    import re

    svg = _ring_svg(10.0, tmp_path)
    strokes = set(re.findall(r'stroke="(rgb\([^)]*\))"', svg))
    assert strokes == {"rgb(0,0,0)"}


def test_preset_for_hardware_type_selects_the_nut_preset():
    from catalog.render import preset_for_hardware_type, NUT_PRESET, DEFAULT_AXIS_Z

    assert preset_for_hardware_type("nut") is NUT_PRESET
    assert preset_for_hardware_type("washer") is DEFAULT_AXIS_Z
    assert preset_for_hardware_type("screw") is DEFAULT_AXIS_Z


def test_nut_preset_renders_two_height_aligned_views(tmp_path):
    import re
    from catalog.models.hex_nut import hex_nut
    from catalog.render import render_two_views, NUT_PRESET

    part = hex_nut(s=18.0, m=10.8, bore=10.2)
    out = tmp_path / "nut.svg"
    render_two_views(part, NUT_PRESET, str(out))

    text = out.read_text()
    assert "Visible" in text and "Hidden" in text and "Center" in text
    # Two views side by side: wider than a single face view of an 18mm-across-flats nut.
    vb = re.search(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) [\d.]+"', text)
    assert vb is not None and float(vb.group(1)) > 20.0


# Synthetic fixtures (NOT real standards), copied from test_slotted_screw.py.
CHEESE = dict(head="cheese", drive="slot", dk=16.0, k=6.0, length=30.0, d_shank=10.0,
              drive_w=2.5, drive_t=2.0)
CSK = {**CHEESE, "head": "countersunk"}
CROSS = {**CHEESE, "drive": "cross", "drive_m": 8.0, "drive_w": 2.0, "drive_t": 2.0}

_NUM = r"-?\d+(?:\.\d+)?"
_END_TOLERANCE = 1e-3
_RADIUS_TOLERANCE = 0.01


def _layer(svg_text: str, layer: str):
    import xml.etree.ElementTree as ET

    root = ET.fromstring(svg_text)
    return next(
        g for g in root.iter()
        if g.tag.rsplit("}", 1)[-1] == "g" and g.get("id") == layer
    )


def _polylines(group) -> list[list[tuple[float, float]]]:
    """Every <line> and <path> of a layer as a list of points (subpaths split)."""
    import re

    shapes = []
    for el in group:
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "line":
            shapes.append([
                (float(el.get("x1")), float(el.get("y1"))),
                (float(el.get("x2")), float(el.get("y2"))),
            ])
        elif tag == "path":
            for sub in re.split(r"(?=M)", el.get("d")):
                pts = [(float(x), float(y))
                       for x, y in re.findall(rf"({_NUM})[ ,]+({_NUM})", sub)]
                if pts:
                    shapes.append(pts)
    return shapes


def _uncut(shape):
    from catalog.models.slotted_screw import slotted_screw

    return slotted_screw(**{**shape, "cut_drive": False})


def _simplified_svg(tmp_path: Path, shape, name="simplified", thread_dots=None,
                    **views_kwargs) -> str:
    from catalog.drive_marks import DriveMark
    from catalog.render import render_two_views, DEFAULT_AXIS_Z
    from catalog.views import SimplifiedViews

    part = _uncut(shape)
    kwargs = {"front_part": part, "side_part": part,
              "front_mark": DriveMark(shape["drive"], shape["dk"]), **views_kwargs}
    out = tmp_path / f"{name}.svg"
    render_two_views(part, DEFAULT_AXIS_Z, str(out), views=SimplifiedViews(**kwargs),
                     thread_dots=thread_dots)
    return out.read_text()


def _layer_ids(svg_text: str) -> set[str]:
    import xml.etree.ElementTree as ET

    return {g.get("id") for g in ET.fromstring(svg_text).iter()
            if g.tag.rsplit("}", 1)[-1] == "g" and g.get("id")}


# Committed base drawings of three families without simplified views: a nut, a bolt with
# hidden lines and a washer.
_UNCHANGED_IDS = ("iso4032", "din186", "din125")


@pytest.mark.parametrize("sid", _UNCHANGED_IDS)
def test_render_without_views_matches_the_committed_drawing_byte_for_byte(tmp_path: Path, sid):
    from catalog.build_catalog import _load_dimensions
    from catalog.models._registry import build_part
    from catalog.render import render_two_views, preset_for_hardware_type

    entry = _load_dimensions("catalog/dimensions")[sid]
    out = tmp_path / f"{sid}.svg"
    render_two_views(build_part(entry["family"], entry["shape"]),
                     preset_for_hardware_type(entry["hardwareType"]), str(out), views=None)

    assert out.read_bytes() == Path(f"catalog/out/{sid}.svg").read_bytes()


# One base drawing per simplified family and drive. iso4762 has socket depth k/2, where a pocket
# floor drawn at socket_depth instead of k - socket_depth looks the same; iso14579, din7984 and
# iso7380 (button head) do not.
_SIMPLIFIED_IDS = ("din84", "iso7046", "iso4762", "iso14579", "din7984", "iso7380", "din916",
                   "iso7379")


@pytest.mark.parametrize("sid", _SIMPLIFIED_IDS)
def test_render_with_simplified_views_matches_the_committed_drawing_byte_for_byte(
        tmp_path: Path, sid):
    from catalog.build_catalog import _load_dimensions
    from catalog.models._registry import build_part, simplified_views
    from catalog.render import render_two_views, preset_for_hardware_type

    entry = _load_dimensions("catalog/dimensions")[sid]
    out = tmp_path / f"{sid}.svg"
    render_two_views(build_part(entry["family"], entry["shape"]),
                     preset_for_hardware_type(entry["hardwareType"]), str(out),
                     views=simplified_views(entry["family"], entry["shape"]))

    assert out.read_bytes() == Path(f"catalog/out/{sid}.svg").read_bytes()


def test_side_point_maps_the_model_axis_onto_the_side_view():
    from catalog.views import side_point, side_segment

    assert side_point(6.0, 2.0) == (-6.0, 2.0)
    assert side_segment(6.0, 2.0, 0.0, -2.0) == ((-6.0, 2.0), (0.0, -2.0))


def test_simplified_render_has_no_hidden_group(tmp_path: Path):
    svg = _simplified_svg(tmp_path, CHEESE)

    assert "Hidden" not in _layer_ids(svg)
    assert {"Visible", "Center", "Solid"} <= _layer_ids(svg)


def _simplified_gap_mm(svg_text: str) -> float:
    from catalog.render import CENTER_OVERHANG_DOTS, HEAD_STUB_DOTS, VIEW_CLEARANCE_DOTS

    return (HEAD_STUB_DOTS + CENTER_OVERHANG_DOTS + VIEW_CLEARANCE_DOTS) * _dot_mm(svg_text)


def test_side_symbols_are_drawn_once_on_visible_shifted_with_the_side_view(tmp_path: Path):
    from catalog.views import side_segment

    symbol = side_segment(CHEESE["k"], 2.0, 0.0, 2.0)
    svg = _simplified_svg(tmp_path, CHEESE, side_symbols=(symbol,))
    # Head view spans x in [-dk/2, dk/2]; the side view starts one gap later at u = -k.
    shift = CHEESE["dk"] / 2 + _simplified_gap_mm(svg) + CHEESE["k"]
    expected = [(u + shift, v) for u, v in symbol]

    def is_symbol(points):
        return len(points) == 2 and all(
            math.dist(p, q) < 1e-3 for p, q in zip(sorted(points), sorted(expected)))

    assert sum(is_symbol(p) for p in _polylines(_layer(svg, "Visible"))) == 1
    assert not any(is_symbol(p) for p in _polylines(_layer(svg, "Center")))


def test_side_part_is_projected_in_place_of_part(tmp_path: Path):
    longer = {**CHEESE, "length": 50.0}
    svg = _simplified_svg(tmp_path, CHEESE, side_part=_uncut(longer))

    shift = CHEESE["dk"] / 2 + _simplified_gap_mm(svg) + CHEESE["k"]
    xs = [x for pts in _polylines(_layer(svg, "Visible")) for x, _ in pts]
    assert max(xs) == pytest.approx(shift + longer["length"], abs=1e-3)


def _solid_paths(svg_text: str) -> list[list[tuple[float, float]]]:
    return _polylines(_layer(svg_text, "Solid"))


def _dot_mm(svg_text: str) -> float:
    from catalog.render import dots_to_drawing_mm

    return dots_to_drawing_mm(1.0, _stroke_width(svg_text, "Visible"))


def test_solid_layer_is_filled_black_without_an_outline(tmp_path: Path):
    solid = _layer(_simplified_svg(tmp_path, CHEESE), "Solid")

    assert solid.get("fill") == "rgb(0,0,0)"
    assert solid.get("stroke") == "none"


@pytest.mark.parametrize("drive", ["slot", "cross"])
def test_solid_layer_holds_the_drive_mark_polygon(tmp_path: Path, drive):
    from catalog.drive_marks import DriveMark, mark_polygons

    shape = CHEESE if drive == "slot" else CROSS
    svg = _simplified_svg(tmp_path, shape, name=drive)
    (expected,) = mark_polygons(DriveMark(drive, shape["dk"]), _dot_mm(svg))

    (path,) = _solid_paths(svg)
    if math.dist(path[0], path[-1]) < _END_TOLERANCE:
        path = path[:-1]
    assert len(path) == len(expected)
    assert all(math.dist(p, q) < 2e-3 for p, q in zip(path, expected))


def test_slot_mark_keeps_its_dot_floor_on_a_small_head(tmp_path: Path):
    # A 4 mm head on a 60 mm screw: 0.16 D is far below 4.5 printed dots.
    small = {**CHEESE, "dk": 4.0, "k": 2.0, "d_shank": 2.0, "length": 60.0,
             "drive_w": 0.6, "drive_t": 0.5}
    svg = _simplified_svg(tmp_path, small)
    dot = _dot_mm(svg)
    assert 0.16 * small["dk"] < 4.5 * dot

    (path,) = _solid_paths(svg)
    across = [(y - x) / math.sqrt(2) for x, y in path]
    assert max(across) - min(across) == pytest.approx(4.5 * dot, abs=2e-3)


def _distance_to_segment(p, a, b) -> float:
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def test_head_view_centre_lines_stay_outside_the_head_circle(tmp_path: Path):
    svg = _simplified_svg(tmp_path, CHEESE)
    radius = CHEESE["dk"] / 2

    segments = [pts for pts in _polylines(_layer(svg, "Center")) if len(pts) == 2]
    assert all(_distance_to_segment((0.0, 0.0), a, b) >= radius - _END_TOLERANCE
               for a, b in segments)
    stub_starts = {(round(a[0], 3), round(a[1], 3)) for a, _ in segments}
    assert {(radius, 0.0), (-radius, 0.0), (0.0, radius), (0.0, -radius)} <= stub_starts


def test_side_view_centre_line_still_crosses_the_side_view(tmp_path: Path):
    svg = _simplified_svg(tmp_path, CHEESE)
    side_start = CHEESE["dk"] / 2 + _simplified_gap_mm(svg)
    side_end = side_start + CHEESE["k"] + CHEESE["length"]
    middle = (side_start + side_end) / 2

    on_axis = [(a, b) for a, b in (pts for pts in _polylines(_layer(svg, "Center"))
                                   if len(pts) == 2)
               if abs(a[1]) < 1e-3 and abs(b[1]) < 1e-3]
    assert any(math.isclose(a[0], middle, abs_tol=1e-3) for a, _ in on_axis)
    assert max(max(a[0], b[0]) for a, b in on_axis) > side_end


CHEESE_CROWN = {**CHEESE, "crown_r": 0.5}


@pytest.mark.parametrize("shape", [CHEESE, CSK, CHEESE_CROWN],
                         ids=["cheese", "countersunk", "cheese_crown"])
def test_simplified_head_outline_is_one_closed_circle(tmp_path: Path, shape):
    svg = _simplified_svg(tmp_path, shape)

    radius = shape["dk"] / 2
    closed_circles = [
        pts for pts in _polylines(_layer(svg, "Visible"))
        if len(pts) > 2
        and math.dist(pts[0], pts[-1]) < _END_TOLERANCE
        and all(abs(math.hypot(x, y) - radius) < _RADIUS_TOLERANCE for x, y in pts)
    ]
    assert len(closed_circles) == 1


def _image_points(svg_text: str, points):
    """Drawing points as the SVG image shows them, through the outer group's transform."""
    import xml.etree.ElementTree as ET

    outer = next(g for g in ET.fromstring(svg_text) if g.tag.rsplit("}", 1)[-1] == "g")
    assert outer.get("transform") == "scale(1,-1)"
    return [(x, -y) for x, y in points]


def _closed(path):
    assert math.dist(path[0], path[-1]) < _END_TOLERANCE
    return path[:-1]


def _mark_svg(tmp_path: Path, kind: str, head_d: float | None = None) -> str:
    from catalog.drive_marks import DriveMark

    mark = DriveMark(kind, CHEESE["dk"] if head_d is None else head_d)
    return _simplified_svg(tmp_path, CHEESE, name=kind, front_mark=mark)


def test_hex_socket_is_one_closed_hexagon_on_visible_with_no_solid_group(tmp_path: Path):
    from catalog.drive_marks import DriveMark, mark_outlines

    svg = _mark_svg(tmp_path, "hex_socket")
    (expected,) = mark_outlines(DriveMark("hex_socket", CHEESE["dk"]), _dot_mm(svg))

    hexagons = [_closed(p) for p in _polylines(_layer(svg, "Visible"))
                if len(p) == 7 and all(any(math.dist(q, e) < 2e-3 for e in expected) for q in p)]
    assert len(hexagons) == 1
    assert "Solid" not in _layer_ids(svg)


def test_hex_socket_shows_a_corner_up_in_the_image(tmp_path: Path):
    svg = _mark_svg(tmp_path, "hex_socket")
    (hexagon,) = [p for p in _polylines(_layer(svg, "Visible")) if len(p) == 7]

    top = min(_image_points(svg, hexagon), key=lambda p: p[1])
    assert top == pytest.approx((0.0, -0.31 * CHEESE["dk"]), abs=2e-3)


def test_hexalobular_is_a_filled_solid_path_with_a_lobe_up_in_the_image(tmp_path: Path):
    from catalog.drive_marks import DriveMark, mark_polygons

    svg = _mark_svg(tmp_path, "hexalobular")
    (expected,) = mark_polygons(DriveMark("hexalobular", CHEESE["dk"]), _dot_mm(svg))

    (path,) = _solid_paths(svg)
    path = _closed(path)
    assert len(path) == len(expected)
    assert all(any(math.dist(p, q) < 2e-3 for q in expected) for p in path)
    top = min(_image_points(svg, path), key=lambda p: p[1])
    assert top == pytest.approx((0.0, -0.35 * CHEESE["dk"]), abs=2e-3)


@pytest.mark.parametrize("head_d", [CHEESE["dk"] * 1.1, CHEESE["dk"] * 0.9], ids=["big", "small"])
def test_a_mark_for_another_head_diameter_is_refused(tmp_path: Path, head_d):
    with pytest.raises(ValueError, match="head_d"):
        _mark_svg(tmp_path, "slot", head_d=head_d)


def _shank_run(shape, **over):
    from catalog.views import ThreadRun

    return ThreadRun(**{"z_from": -shape["length"], "z_to": 0.0,
                        "radius": shape["d_shank"] / 2, **over})


def _side_shift(shape, svg_text: str) -> float:
    """How far the side view moves right: head view to x = dk/2, the gap, then u = -k."""
    return shape["dk"] / 2 + _simplified_gap_mm(svg_text) + shape["k"]


def _thread_lines(svg_text: str) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    return sorted(tuple(sorted(pts)) for pts in _polylines(_layer(svg_text, "Thread")))


def _expected_thread_lines(shape, run, inset, svg_text):
    from catalog.views import side_segment

    x, shift = run.radius - inset, _side_shift(shape, svg_text)
    return sorted(tuple(sorted((u + shift, v) for u, v in side_segment(run.z_from, side * x,
                                                                       run.z_to, side * x)))
                  for side in (1.0, -1.0))


def _lines_match(actual, expected) -> bool:
    return len(actual) == len(expected) and all(
        math.dist(p, q) < 2e-3 for a, e in zip(actual, expected) for p, q in zip(a, e))


def test_thread_runs_draw_nothing_without_a_thread_pen(tmp_path: Path):
    with_runs = _simplified_svg(tmp_path, CHEESE, name="runs", side_threads=(_shank_run(CHEESE),))
    without = _simplified_svg(tmp_path, CHEESE, name="plain")

    assert with_runs == without
    assert "Thread" not in _layer_ids(with_runs)


def test_thread_layer_is_continuous_pure_black_at_the_thread_pen(tmp_path: Path):
    svg = _simplified_svg(tmp_path, CHEESE, thread_dots=1.5, side_threads=(_shank_run(CHEESE),))
    thread = _layer(svg, "Thread")

    assert thread.get("stroke") == "rgb(0,0,0)"
    assert thread.get("stroke-dasharray") is None
    assert _printed_dots(svg, "Thread") == pytest.approx(1.5, abs=0.02)
    assert _printed_dots(svg, "Visible") == pytest.approx(2.5, abs=0.02)


def test_each_run_draws_two_lines_along_its_threaded_length(tmp_path: Path):
    from catalog.render import THREAD_INSET_RATIO, THREAD_MIN_INSET_DOTS

    runs = (_shank_run(CHEESE, z_from=-30.0, z_to=-12.0), _shank_run(CHEESE, z_from=-8.0))
    svg = _simplified_svg(tmp_path, CHEESE, thread_dots=2.0, side_threads=runs)
    inset = max(THREAD_INSET_RATIO * CHEESE["d_shank"], THREAD_MIN_INSET_DOTS * _dot_mm(svg))

    expected = sorted(line for run in runs
                      for line in _expected_thread_lines(CHEESE, run, inset, svg))
    assert _lines_match(_thread_lines(svg), expected)


# A slim screw: the drawing is long, so one printed dot is large against 0.15 d.
SLIM = {**CHEESE, "dk": 10.0, "k": 4.0, "d_shank": 6.0, "length": 60.0, "drive_w": 1.6,
        "drive_t": 1.2}
# A stubby screw: 0.15 d is several printed dots.
STUBBY = {**CHEESE, "dk": 40.0, "d_shank": 30.0, "length": 10.0}


def test_thread_inset_keeps_its_dot_floor_on_a_slim_screw(tmp_path: Path):
    from catalog.render import THREAD_INSET_RATIO, THREAD_MIN_INSET_DOTS

    run = _shank_run(SLIM)
    svg = _simplified_svg(tmp_path, SLIM, thread_dots=1.5, side_threads=(run,))
    floor = THREAD_MIN_INSET_DOTS * _dot_mm(svg)
    assert THREAD_MIN_INSET_DOTS == 4.5
    assert THREAD_INSET_RATIO * SLIM["d_shank"] < floor

    assert _lines_match(_thread_lines(svg), _expected_thread_lines(SLIM, run, floor, svg))


def test_thread_inset_is_0_15_d_on_a_stubby_screw(tmp_path: Path):
    from catalog.render import THREAD_INSET_RATIO, THREAD_MIN_INSET_DOTS

    run = _shank_run(STUBBY)
    svg = _simplified_svg(tmp_path, STUBBY, thread_dots=1.5, side_threads=(run,))
    ratio = 0.15 * STUBBY["d_shank"]
    assert THREAD_INSET_RATIO == 0.15
    assert ratio > THREAD_MIN_INSET_DOTS * _dot_mm(svg)

    assert _lines_match(_thread_lines(svg), _expected_thread_lines(STUBBY, run, ratio, svg))


def test_max_inset_caps_the_thread_inset(tmp_path: Path):
    run = _shank_run(STUBBY, max_inset=1.0)
    svg = _simplified_svg(tmp_path, STUBBY, thread_dots=1.5, side_threads=(run,))

    assert _lines_match(_thread_lines(svg), _expected_thread_lines(STUBBY, run, 1.0, svg))


def test_a_thread_pen_without_runs_writes_no_thread_group(tmp_path: Path):
    svg = _simplified_svg(tmp_path, CHEESE, thread_dots=1.5)

    assert "Thread" not in _layer_ids(svg)
    assert svg == _simplified_svg(tmp_path, CHEESE, name="plain")


def test_a_thread_inset_that_reaches_the_axis_is_refused(tmp_path: Path):
    run = _shank_run(CHEESE, radius=0.5)

    with pytest.raises(ValueError, match="inset"):
        _simplified_svg(tmp_path, CHEESE, thread_dots=1.5, side_threads=(run,))


# --- Centre lines and the gap between the views, in printed dots ---

_DOT_TOLERANCE = 0.01


def _render(tmp_path: Path, kind: str) -> str:
    return _simplified_svg(tmp_path, CHEESE) if kind == "simplified" else _ring_svg(20.0, tmp_path)


def _box(points) -> tuple[float, float, float, float]:
    xs, ys = [x for x, _ in points], [y for _, y in points]
    return min(xs), min(ys), max(xs), max(ys)


def _two_views(svg_text: str):
    """Outline box of the head and of the side view, and the Center segments of each.

    The views are told apart by the white between them: their Visible shapes cover two
    separate spans of x, and each Center segment belongs to the span its middle is nearer.
    """
    shapes = _polylines(_layer(svg_text, "Visible"))
    spans = sorted((min(x for x, _ in s), max(x for x, _ in s)) for s in shapes)
    merged = [list(spans[0])]
    for lo, hi in spans[1:]:
        if lo <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], hi)
        else:
            merged.append([lo, hi])
    assert len(merged) == 2
    split = (merged[0][1] + merged[1][0]) / 2

    def middle_x(segment):
        return (segment[0][0] + segment[-1][0]) / 2

    centre = _polylines(_layer(svg_text, "Center"))
    return (_box([p for s in shapes for p in s if p[0] < split]),
            _box([p for s in shapes for p in s if p[0] > split]),
            [s for s in centre if middle_x(s) < split],
            [s for s in centre if middle_x(s) > split])


@pytest.mark.parametrize("kind", ["simplified", "plain"])
def test_side_view_axis_overhangs_both_ends_by_the_overhang_in_dots(tmp_path: Path, kind):
    from catalog.render import CENTER_OVERHANG_DOTS

    svg = _render(tmp_path, kind)
    _, side, _, side_axis = _two_views(svg)
    xs = [x for s in side_axis for x, _ in s]

    dot = _dot_mm(svg)
    assert (side[0] - min(xs)) / dot == pytest.approx(CENTER_OVERHANG_DOTS, abs=_DOT_TOLERANCE)
    assert (max(xs) - side[2]) / dot == pytest.approx(CENTER_OVERHANG_DOTS, abs=_DOT_TOLERANCE)


def test_head_view_cross_overhangs_the_outline_by_the_overhang_in_dots(tmp_path: Path):
    from catalog.render import CENTER_OVERHANG_DOTS

    svg = _render(tmp_path, "plain")
    front, _, cross, _ = _two_views(svg)
    xmin, ymin, xmax, ymax = _box([p for s in cross for p in s])

    dot = _dot_mm(svg)
    overhangs = [front[0] - xmin, front[1] - ymin, xmax - front[2], ymax - front[3]]
    assert [o / dot for o in overhangs] == pytest.approx([CENTER_OVERHANG_DOTS] * 4,
                                                         abs=_DOT_TOLERANCE)


def test_head_view_stubs_run_the_stub_length_in_dots_from_the_outline(tmp_path: Path):
    from catalog.render import HEAD_STUB_DOTS

    svg = _render(tmp_path, "simplified")
    front, _, stubs, _ = _two_views(svg)
    xmin, ymin, xmax, ymax = _box([p for s in stubs for p in s])

    dot = _dot_mm(svg)
    assert len(stubs) == 4
    assert [math.dist(s[0], s[-1]) / dot for s in stubs] == pytest.approx(
        [HEAD_STUB_DOTS] * 4, abs=_DOT_TOLERANCE)
    overhangs = [front[0] - xmin, front[1] - ymin, xmax - front[2], ymax - front[3]]
    assert [o / dot for o in overhangs] == pytest.approx([HEAD_STUB_DOTS] * 4,
                                                         abs=_DOT_TOLERANCE)


@pytest.mark.parametrize("kind", ["simplified", "plain"])
def test_white_between_the_views_centre_line_tips_is_the_clearance_in_dots(tmp_path: Path, kind):
    from catalog.render import VIEW_CLEARANCE_DOTS

    svg = _render(tmp_path, kind)
    _, _, head, side_axis = _two_views(svg)
    head_tip = max(x for s in head for x, _ in s)
    side_tip = min(x for s in side_axis for x, _ in s)

    assert (side_tip - head_tip) / _dot_mm(svg) == pytest.approx(VIEW_CLEARANCE_DOTS,
                                                                 abs=_DOT_TOLERANCE)


# din7991's viewBox on master, before lengths in dots. Measured 2026-12-15 over all 125 drawings:
# it has the least room in the slot (-1.35% with 6-dot head stubs, +0.11% with 5).
_DIN7991_MASTER_VIEW_BOX = (106.792, 36.292)


def _slot_scale(width: float, height: float) -> float:
    return min(_SLOT_W_MM / width, _SLOT_H_MM / height)


def test_tightest_simplified_drawing_prints_no_smaller_than_on_master(tmp_path: Path):
    from catalog.build_catalog import _load_dimensions
    from catalog.models._registry import build_part, simplified_views
    from catalog.render import render_two_views, preset_for_hardware_type

    entry = _load_dimensions("catalog/dimensions")["din7991"]
    out = tmp_path / "din7991.svg"
    render_two_views(build_part(entry["family"], entry["shape"]),
                     preset_for_hardware_type(entry["hardwareType"]), str(out),
                     views=simplified_views(entry["family"], entry["shape"]))

    assert _slot_scale(*_view_box(out.read_text())) >= _slot_scale(*_DIN7991_MASTER_VIEW_BOX)


def _enters(segment, box) -> bool:
    # Every Center segment is horizontal or vertical, so it is its own bounding box.
    (x0, y0), (x1, y1) = segment[0], segment[-1]
    return (min(x0, x1) < box[2] and max(x0, x1) > box[0]
            and min(y0, y1) < box[3] and max(y0, y1) > box[1])


@pytest.mark.parametrize("kind", ["simplified", "plain"])
def test_no_centre_line_enters_the_other_view(tmp_path: Path, kind):
    front, side, head, side_axis = _two_views(_render(tmp_path, kind))

    assert not any(_enters(s, side) for s in head)
    assert not any(_enters(s, front) for s in side_axis)


@pytest.mark.parametrize("kind", ["simplified", "plain"])
def test_pens_print_their_dots_with_lengths_given_in_dots(tmp_path: Path, kind):
    from catalog.render import CENTER_DOTS, VISIBLE_DOTS

    svg = _render(tmp_path, kind)

    assert _printed_dots(svg, "Visible") == pytest.approx(VISIBLE_DOTS, abs=_DOT_TOLERANCE)
    assert _printed_dots(svg, "Center") == pytest.approx(CENTER_DOTS, abs=_DOT_TOLERANCE)


def test_pen_solve_raises_when_the_dot_lengths_alone_outgrow_the_slot(tmp_path: Path,
                                                                     monkeypatch):
    from catalog import render

    monkeypatch.setattr(render, "VIEW_CLEARANCE_DOTS", 1000.0)

    with pytest.raises(ValueError, match="converge"):
        _ring_svg(20.0, tmp_path)
