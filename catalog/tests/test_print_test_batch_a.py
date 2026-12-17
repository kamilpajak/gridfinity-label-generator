import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from catalog.drive_marks import DriveMark
from catalog import render
from catalog.qa import print_test_batch_a as batch
from catalog.render import PRINT_DPI, dots_to_drawing_mm

ROOT = Path(__file__).resolve().parents[2]
SERVED = ROOT / "catalog/out"
DOT_MM = 25.4 / PRINT_DPI
SLOT_W_MM, SLOT_H_MM = 11.4, 10.0
# The strip is the 10 mm printable height in whole dots: round(141.73).
STRIP_H_DOTS = 142
_THREAD_GROUP = re.compile(r'\n *<g [^>]*id="Thread">.*?</g>', re.S)
SHIPPED_ORDER = [
    "din84", "din85", "din963", "din964", "iso7045", "iso7046", "iso7047",
    "iso4762", "iso14579", "din6912", "din7984", "iso14580", "din7991", "iso7380",
    "din913", "din914", "din915", "din916",
    "iso7379",
]
THREAD_DRAWINGS = ["iso4762", "din916", "iso7379"]
MARKS = ["slot", "cross", "hex_socket", "hexalobular"]
# The drive mark each group 1 drawing carries in its head view.
SHIPPED_MARKS = {
    **dict.fromkeys(["din84", "din85", "din963", "din964"], "slot"),
    **dict.fromkeys(["iso7045", "iso7046", "iso7047"], "cross"),
    **dict.fromkeys(["iso14579", "iso14580"], "hexalobular"),
    **dict.fromkeys(["iso4762", "din6912", "din7984", "din7991", "iso7380",
                     "din913", "din914", "din915", "din916", "iso7379"], "hex_socket"),
}
MARK_GROUPS = [4, 5, 6]
CENTRE_LINES = {4: "stubs", 5: "full cross", 6: "none"}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("batch-a")
    index = batch.build(out)
    return out, index


def _group(index: dict, bars: int) -> dict:
    (group,) = [g for g in index["groups"] if g["bars"] == bars]
    return group


def _cells(group: dict) -> list[dict]:
    """The group's cells in tape order, one per column."""
    return group["cells"]


def _pairs(group: dict) -> list[tuple[dict, dict]]:
    """Neighbouring cells of a thread group: phase 0, then the copy half a dot lower."""
    cells = _cells(group)
    return list(zip(cells[0::2], cells[1::2], strict=True))


def _layer(svg_text: str, layer_id: str):
    for g in ET.fromstring(svg_text).iter():
        if g.tag.rsplit("}", 1)[-1] == "g" and g.get("id") == layer_id:
            return g
    return None


def _view_box(svg_text: str) -> list[float]:
    return [float(v) for v in ET.fromstring(svg_text).get("viewBox").split()]


def test_build_writes_one_strip_index_and_one_svg_per_cell_and_nothing_else(built):
    out, index = built

    assert json.loads((out / "index.json").read_text()) == index
    assert index["png"] == "strip-batch-a-360dpi.png"
    assert index["dpi"] == PRINT_DPI
    cells = [cell["svg"] for group in index["groups"] for cell in _cells(group)]
    assert len(cells) == len(set(cells))
    assert sorted(p.name for p in out.iterdir()) == sorted(cells + ["index.json"])


def test_the_strip_has_six_groups_numbered_by_their_bars(built):
    _, index = built

    assert [g["bars"] for g in index["groups"]] == [1, 2, 3, 4, 5, 6]
    assert [g["layout"] for g in index["groups"]] == [
        "fit", "fit", "fit", "true size", "true size", "true size"]
    assert all(g["label"] and g["cells"] for g in index["groups"])
    for group in index["groups"]:
        assert all(cell["drawing"] and cell["variant"] for cell in _cells(group))


@pytest.mark.parametrize("bars", [1, 2, 3, 4, 5, 6])
def test_every_column_holds_exactly_one_cell(built, bars):
    _, index = built
    group = _group(index, bars)

    assert "columns" not in group
    assert [cell["column"] for cell in _cells(group)] == list(range(1, len(_cells(group)) + 1))
    assert all("top" not in cell and "bottom" not in cell for cell in _cells(group))
    assert "one row" in index["reading"] and "bottom" not in index["reading"]


def test_group_1_holds_the_shipped_drawings_one_per_column_in_family_order(built):
    _, index = built

    assert [cell["drawing"] for cell in _cells(_group(index, 1))] == SHIPPED_ORDER


def test_group_1_holds_every_batch_a_base_drawing_with_its_family(built):
    _, index = built
    standards = json.loads((SERVED / "manifest.json").read_text())["standards"]
    cells = _cells(_group(index, 1))
    families = {cell["family"] for cell in cells}

    assert families == {"slotted_screw", "socket_screw", "set_screw", "shoulder_screw"}
    for family in families:
        expected = {sid for sid, entry in standards.items()
                    if entry["family"] == family and "alias_of" not in entry}
        assert {c["drawing"] for c in cells if c["family"] == family} == expected


def test_group_1_cells_are_the_served_drawings_byte_for_byte(built):
    out, index = built

    for cell in _cells(_group(index, 1)):
        served = (SERVED / f"{cell['drawing']}.svg").read_bytes()
        assert (out / cell["svg"]).read_bytes() == served, cell["svg"]


def _slot_scale(svg_text: str) -> float:
    _, _, w, h = _view_box(svg_text)
    return min(SLOT_W_MM / w, SLOT_H_MM / h)


def test_group_1_cells_record_the_printed_head_measured_on_the_served_drawing(built):
    _, index = built

    for cell in _cells(_group(index, 1)):
        svg = (SERVED / f"{cell['drawing']}.svg").read_text()
        head = next(el for el in _layer(svg, "Visible") if el.tag.rsplit("}", 1)[-1] == "path")
        xs = [x for x, _ in _points(head.get("d"))]
        measured = (max(xs) - min(xs)) * _slot_scale(svg) / DOT_MM
        assert cell["head_dots"] == pytest.approx(measured, abs=0.05), cell["drawing"]


def test_group_1_cells_record_the_drive_mark_of_their_head_view(built):
    _, index = built

    assert {cell["drawing"]: cell["mark"] for cell in _cells(_group(index, 1))} == SHIPPED_MARKS


def test_the_index_has_no_overall_mark_head_sizes(built):
    _, index = built

    assert "mark_heads" not in index


@pytest.mark.parametrize("bars, pen", [(2, 1.5), (3, 2.0)])
def test_thread_groups_hold_each_drawing_followed_by_its_half_dot_copy(built, bars, pen):
    _, index = built
    group = _group(index, bars)

    assert group["thread_dots"] == pen
    assert [(cell["drawing"], cell["shift_dots"]) for cell in _cells(group)] == [
        (sid, shift) for sid in THREAD_DRAWINGS for shift in (0.0, 0.5)]


@pytest.mark.parametrize("bars", [2, 3])
def test_thread_copies_move_the_drawing_half_a_printed_dot_down_and_nothing_else(built, bars):
    out, index = built

    for base, copy in _pairs(_group(index, bars)):
        base_svg = (out / base["svg"]).read_text()
        shifted_svg = (out / copy["svg"]).read_text()
        x, y, w, h = _view_box(base_svg)
        scale = min(SLOT_W_MM / w, SLOT_H_MM / h)

        sx, sy, sw, sh = _view_box(shifted_svg)
        assert (sx, sw, sh) == (x, w, h), copy["svg"]
        assert (y - sy) * scale == pytest.approx(0.5 * DOT_MM, abs=1e-6), copy["svg"]
        strip_box = re.compile(r'viewBox="[^"]*"')
        assert strip_box.sub("", shifted_svg, 1) == strip_box.sub("", base_svg, 1)


@pytest.mark.parametrize("bars", [2, 3])
def test_thread_copies_sit_in_the_same_slot_on_the_same_whole_dot_as_their_drawing(built, bars):
    _, index = built

    for base, copy in _pairs(_group(index, bars)):
        assert isinstance(base["top_dots"], int), base["svg"]
        assert (copy["top_dots"], copy["size_mm"]) == (base["top_dots"], base["size_mm"]), (
            copy["svg"])


@pytest.mark.parametrize("bars", [2, 3])
def test_thread_drawings_differ_from_the_served_drawing_only_by_a_thread_group(built, bars):
    out, index = built
    group = _group(index, bars)

    for base, _ in _pairs(group):
        svg = (out / base["svg"]).read_text()
        served = (SERVED / f"{base['drawing']}.svg").read_text()
        thread = _layer(svg, "Thread")
        visible = float(_layer(svg, "Visible").get("stroke-width"))
        assert thread is not None, base["svg"]
        assert float(thread.get("stroke-width")) == pytest.approx(
            dots_to_drawing_mm(group["thread_dots"], visible), abs=1e-3)
        assert len(_THREAD_GROUP.findall(svg)) == 1
        assert _THREAD_GROUP.sub("", svg) == served, base["svg"]


@pytest.mark.parametrize("bars", [1, 2, 3])
def test_drawing_cells_have_the_size_of_the_label_slot_fit(built, bars):
    out, index = built

    for cell in _cells(_group(index, bars)):
        svg = (out / cell["svg"]).read_text()
        _, _, w, h = _view_box(svg)
        scale = _slot_scale(svg)
        assert cell["size_mm"] == pytest.approx([w * scale, h * scale], abs=1e-6), cell["svg"]
        assert max(cell["size_mm"][0] - SLOT_W_MM, cell["size_mm"][1] - SLOT_H_MM) == (
            pytest.approx(0.0, abs=1e-6)), cell["svg"]


@pytest.mark.parametrize("bars", MARK_GROUPS)
def test_mark_cells_have_their_true_size(built, bars):
    out, index = built

    for cell in _cells(_group(index, bars)):
        _, _, w, h = _view_box((out / cell["svg"]).read_text())
        assert cell["size_mm"] == pytest.approx([w, h], abs=1e-6), cell["svg"]


@pytest.mark.parametrize("bars", [1, 2, 3, 4, 5, 6])
def test_every_cell_is_centred_alone_in_the_tape_height_on_a_whole_dot(built, bars):
    _, index = built

    for cell in _cells(_group(index, bars)):
        height_dots = cell["size_mm"][1] / DOT_MM
        top = cell["top_dots"]
        assert isinstance(top, int), cell["svg"]
        assert abs(top + height_dots / 2 - STRIP_H_DOTS / 2) <= 0.5, cell["svg"]
        assert top >= 0, cell["svg"]
        assert top + height_dots + cell.get("shift_dots", 0.0) <= STRIP_H_DOTS, cell["svg"]


def _smallest_head(index: dict, kind: str) -> tuple[float, list[str]]:
    """The smallest printed head among the group 1 drawings with mark ``kind``, and the
    drawings that print it."""
    heads = {c["drawing"]: c["head_dots"] for c in _cells(_group(index, 1))
             if SHIPPED_MARKS[c["drawing"]] == kind}
    smallest = min(heads.values())
    return smallest, sorted(sid for sid, dots in heads.items() if dots == smallest)


@pytest.mark.parametrize("bars", MARK_GROUPS)
def test_mark_groups_hold_each_mark_once_on_its_smallest_shipped_head(built, bars):
    _, index = built

    assert [(cell["drawing"], cell["head_dots"], cell["head_drawings"])
            for cell in _cells(_group(index, bars))] == [
        (kind, *_smallest_head(index, kind)) for kind in MARKS]


def test_mark_heads_today_are_set_by_these_drawings(built):
    _, index = built

    assert {kind: _smallest_head(index, kind) for kind in MARKS} == {
        "slot": (pytest.approx(42.2, abs=0.05), ["din84"]),
        "cross": (pytest.approx(45.1, abs=0.05), ["iso7047"]),
        "hex_socket": (pytest.approx(27.4, abs=0.05), ["iso4762"]),
        "hexalobular": (pytest.approx(27.4, abs=0.05), ["iso14579"]),
    }


@pytest.mark.parametrize("bars, lines, dots, note", [
    (4, "stubs", render.HEAD_STUB_DOTS, "centre-line stubs"),
    (5, "full cross", render.CENTER_OVERHANG_DOTS, "full centre-line cross"),
    (6, "none", None, "no head-view centre lines"),
])
def test_mark_groups_name_their_centre_lines_in_the_label_and_every_variant(
        built, bars, lines, dots, note):
    _, index = built
    group = _group(index, bars)

    assert (group["centre_lines"], group["centre_line_dots"]) == (lines, dots)
    assert note in group["label"]
    for cell in _cells(group):
        assert cell["variant"] == f"head {cell['head_dots']:.1f} dots, {note}"


def _points(path_d: str) -> list[tuple[float, float]]:
    nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", path_d)]
    return list(zip(nums[0::2], nums[1::2]))


def _head_radius_mm(svg_text: str) -> float:
    visible = _layer(svg_text, "Visible")
    paths = [el for el in visible if el.tag.rsplit("}", 1)[-1] == "path"]
    return max(math.hypot(x, y) for p in paths for x, y in _points(p.get("d")))


@pytest.mark.parametrize("bars", MARK_GROUPS)
def test_mark_cells_keep_their_true_size_with_the_head_circle_in_printed_dots(built, bars):
    out, index = built
    group = _group(index, bars)

    for cell in _cells(group):
        svg = (out / cell["svg"]).read_text()
        root = ET.fromstring(svg)
        x, y, w, h = _view_box(svg)
        assert root.get("width") == f"{w}mm" and root.get("height") == f"{h}mm", cell["svg"]
        assert (x + w / 2, y + h / 2) == pytest.approx((0.0, 0.0), abs=1e-3)
        reach = (cell["head_dots"] / 2 + (group["centre_line_dots"] or 0.0)) * DOT_MM
        assert reach < w / 2 < reach + 2.5 * DOT_MM, cell["svg"]
        assert _head_radius_mm(svg) == pytest.approx(cell["head_dots"] * DOT_MM / 2, abs=1e-3)


def _layer_ids(svg_text: str) -> list[str]:
    return [g.get("id") for g in ET.fromstring(svg_text).iter()
            if g.tag.rsplit("}", 1)[-1] == "g" and g.get("id")]


def _center_lines(svg_text: str) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    return [((float(el.get("x1")), float(el.get("y1"))), (float(el.get("x2")), float(el.get("y2"))))
            for el in _layer(svg_text, "Center") if el.tag.rsplit("}", 1)[-1] == "line"]


# The SVG keeps 3 decimals of a mm, 0.014 printed dot.
DOT_ABS = 0.02


def _stub_dots(svg_text: str, head_dots: float) -> list[tuple[float, float]]:
    """Each head-view stub as (start, end) distance from the head circle, in printed dots."""
    r = head_dots * DOT_MM / 2
    return sorted(((min(math.hypot(*a), math.hypot(*b)) - r) / DOT_MM,
                   (max(math.hypot(*a), math.hypot(*b)) - r) / DOT_MM)
                  for a, b in _center_lines(svg_text))


def _arm_reach_dots(svg_text: str, head_dots: float) -> list[tuple[float, float]]:
    """Each arm of a centre-line cross as (where its first dash starts from the centre, how far
    it runs past the head circle), in printed dots; asserts every dash lies on an axis."""
    lines = _center_lines(svg_text)
    assert all(a[0] == b[0] == 0 or a[1] == b[1] == 0 for a, b in lines)
    arms = []
    for ux, uy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
        arm = sorted((a[0] * ux + a[1] * uy, b[0] * ux + b[1] * uy) for a, b in lines
                     if (a[0] * uy - a[1] * ux, b[0] * uy - b[1] * ux) == (0, 0)
                     and max(a[0] * ux + a[1] * uy, b[0] * ux + b[1] * uy) > 0)
        reach = max(t for dash in arm for t in dash) - head_dots * DOT_MM / 2
        arms.append((arm[0][0] / DOT_MM, reach / DOT_MM))
    return arms


def test_group_4_stubs_start_at_the_head_circle_and_run_the_shipped_head_stub_length(built):
    out, index = built

    for cell in _cells(_group(index, 4)):
        svg = (out / cell["svg"]).read_text()
        assert _stub_dots(svg, cell["head_dots"]) == [
            pytest.approx((0.0, render.HEAD_STUB_DOTS), abs=DOT_ABS)] * 4, cell["svg"]


def test_group_5_cross_runs_through_the_centre_to_the_shipped_overhang_on_both_axes(built):
    out, index = built

    for cell in _cells(_group(index, 5)):
        arms = _arm_reach_dots((out / cell["svg"]).read_text(), cell["head_dots"])
        assert arms == [pytest.approx((0.0, render.CENTER_OVERHANG_DOTS), abs=DOT_ABS)] * 4, (
            cell["svg"])


def test_group_6_cells_have_no_centre_lines(built):
    out, index = built

    for cell in _cells(_group(index, 6)):
        svg = (out / cell["svg"]).read_text()
        assert _layer(svg, "Center") is None, cell["svg"]


@pytest.mark.parametrize("bars", [5, 6])
def test_mark_cells_differ_from_their_group_4_cell_only_in_the_centre_lines(built, bars):
    out, index = built
    # The view box hugs the ink, so it follows the centre lines too.
    center = re.compile(r'\n *<g [^>]*id="Center">.*?</g>|<svg [^>]*>', re.S)

    for stubs, other in zip(_cells(_group(index, 4)), _cells(_group(index, bars)), strict=True):
        stub_svg = (out / stubs["svg"]).read_text()
        other_svg = (out / other["svg"]).read_text()
        assert (other["drawing"], other["head_dots"]) == (stubs["drawing"], stubs["head_dots"])
        assert center.sub("", other_svg) == center.sub("", stub_svg), other["svg"]
        assert other_svg != stub_svg, other["svg"]


def test_mark_centre_lines_follow_the_render_constants(tmp_path, monkeypatch):
    monkeypatch.setattr(render, "HEAD_STUB_DOTS", 7.0)
    monkeypatch.setattr(render, "CENTER_OVERHANG_DOTS", 4.0)
    batch.render_mark("slot", 30.0, tmp_path / "stubs.svg", centre_lines="stubs")
    batch.render_mark("slot", 30.0, tmp_path / "cross.svg", centre_lines="full cross")

    assert _stub_dots((tmp_path / "stubs.svg").read_text(), 30.0) == [
        pytest.approx((0.0, 7.0), abs=DOT_ABS)] * 4
    assert _arm_reach_dots((tmp_path / "cross.svg").read_text(), 30.0) == [
        pytest.approx((0.0, 4.0), abs=DOT_ABS)] * 4


@pytest.mark.parametrize("kind, served", [("slot", "din84"), ("cross", "iso7045"),
                                          ("hex_socket", "iso4762"), ("hexalobular", "iso14579")])
def test_mark_cells_paint_their_layers_in_the_served_drawing_order(built, kind, served):
    out, index = built
    served_order = _layer_ids((SERVED / f"{served}.svg").read_text())

    for bars in MARK_GROUPS:
        expected = [layer for layer in served_order if bars != 6 or layer != "Center"]
        for cell in _cells(_group(index, bars)):
            if cell["drawing"] == kind:
                assert _layer_ids((out / cell["svg"]).read_text()) == expected, cell["svg"]


@pytest.mark.parametrize("head_dots", [27.415, 42.177])
def test_mark_head_circle_and_pens_are_at_the_printed_dot_size(tmp_path, head_dots):
    out = tmp_path / "mark.svg"
    batch.render_mark("slot", head_dots, out)
    svg = out.read_text()

    visible = _layer(svg, "Visible")
    (circle,) = [el for el in visible if el.tag.rsplit("}", 1)[-1] == "path"]
    radii = [math.hypot(x, y) for x, y in _points(circle.get("d"))]
    assert max(radii) == pytest.approx(head_dots * DOT_MM / 2, abs=1e-3)
    assert float(visible.get("stroke-width")) == pytest.approx(2.5 * DOT_MM, abs=1e-3)
    assert float(_layer(svg, "Center").get("stroke-width")) == pytest.approx(
        1.5 * DOT_MM, abs=1e-3)


@pytest.mark.parametrize("centre_lines", ["stubs", "full cross", "none"])
@pytest.mark.parametrize("kind", MARKS)
def test_marks_are_drawn_through_the_drive_mark_module(tmp_path, monkeypatch, kind, centre_lines):
    calls = []

    def spy(real):
        def wrapped(mark, dot):
            calls.append((real.__name__, mark, dot))
            return real(mark, dot)
        return wrapped

    monkeypatch.setattr(batch, "mark_polygons", spy(batch.mark_polygons))
    monkeypatch.setattr(batch, "mark_outlines", spy(batch.mark_outlines))
    batch.render_mark(kind, 27.415, tmp_path / "mark.svg", centre_lines=centre_lines)

    assert sorted(name for name, _, _ in calls) == ["mark_outlines", "mark_polygons"]
    for _, mark, dot in calls:
        assert mark == DriveMark(kind, pytest.approx(27.415 * DOT_MM))
        assert dot == pytest.approx(DOT_MM)


def test_filled_and_outlined_marks_land_on_their_layers(tmp_path):
    for kind, layer in [("slot", "Solid"), ("cross", "Solid"), ("hexalobular", "Solid"),
                        ("hex_socket", "Visible")]:
        out = tmp_path / f"{kind}.svg"
        batch.render_mark(kind, 27.415, out)
        svg = out.read_text()
        paths = [el for el in _layer(svg, layer) if el.tag.rsplit("}", 1)[-1] == "path"]
        expected = 2 if layer == "Visible" else 1  # the head circle shares Visible
        assert len(paths) == expected, kind
        if layer == "Visible":
            assert _layer(svg, "Solid") is None
