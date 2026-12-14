import hashlib
import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from catalog.drive_marks import DriveMark
from catalog.qa import print_test_batch_a as batch
from catalog.render import PRINT_DPI, dots_to_drawing_mm

ROOT = Path(__file__).resolve().parents[2]
SERVED = ROOT / "catalog/out"
DOT_MM = 25.4 / PRINT_DPI
SLOT_W_MM, SLOT_H_MM = 11.4, 10.0
_THREAD_GROUP = re.compile(r'\n *<g [^>]*id="Thread">.*?</g>', re.S)
SHIPPED_ORDER = [
    "din84", "din85", "din963", "din964", "iso7045", "iso7046", "iso7047",
    "iso4762", "iso14579", "din6912", "din7984", "iso14580", "din7991", "iso7380",
    "din913", "din914", "din915", "din916",
    "iso7379",
]
THREAD_DRAWINGS = ["iso7045", "iso4762", "din916", "iso7379"]
MARKS = ["slot", "cross", "hex_socket", "hexalobular"]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("batch-a")
    index = batch.build(out)
    return out, index


def _group(index: dict, bars: int) -> dict:
    (group,) = [g for g in index["groups"] if g["bars"] == bars]
    return group


def _cells(group: dict) -> list[dict]:
    """The group's cells in tape order: each column's top cell, then its bottom cell."""
    return [cell for col in group["columns"] for cell in (col["top"], col["bottom"]) if cell]


def _layer(svg_text: str, layer_id: str):
    for g in ET.fromstring(svg_text).iter():
        if g.tag.rsplit("}", 1)[-1] == "g" and g.get("id") == layer_id:
            return g
    return None


def _view_box(svg_text: str) -> list[float]:
    return [float(v) for v in ET.fromstring(svg_text).get("viewBox").split()]


def _fitted_height_mm(svg_text: str) -> float:
    _, _, w, h = _view_box(svg_text)
    return h * min(SLOT_W_MM / w, SLOT_H_MM / h)


def test_build_writes_one_strip_index_and_one_svg_per_cell_and_nothing_else(built):
    out, index = built

    assert json.loads((out / "index.json").read_text()) == index
    assert index["png"] == "strip-batch-a-360dpi.png"
    assert index["dpi"] == PRINT_DPI
    cells = [cell["svg"] for group in index["groups"] for cell in _cells(group)]
    assert len(cells) == len(set(cells))
    assert sorted(p.name for p in out.iterdir()) == sorted(cells + ["index.json"])


def test_the_strip_has_five_groups_numbered_by_their_bars(built):
    _, index = built

    assert [g["bars"] for g in index["groups"]] == [1, 2, 3, 4, 5]
    assert [g["layout"] for g in index["groups"]] == [
        "fit", "fit", "fit", "true size", "true size"]
    assert all(g["label"] and g["columns"] for g in index["groups"])
    for group in index["groups"]:
        assert [col["column"] for col in group["columns"]] == list(
            range(1, len(group["columns"]) + 1))
        assert all(cell["drawing"] and cell["variant"] for cell in _cells(group))


def test_group_1_packs_the_shipped_drawings_column_major_top_then_bottom(built):
    _, index = built
    group = _group(index, 1)

    assert len(group["columns"]) == 10
    assert [cell["drawing"] for cell in _cells(group)] == SHIPPED_ORDER
    assert [col["top"]["drawing"] for col in group["columns"]] == SHIPPED_ORDER[0::2]
    assert [col["bottom"] and col["bottom"]["drawing"] for col in group["columns"]] == (
        SHIPPED_ORDER[1::2] + [None])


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


@pytest.mark.parametrize("bars, pen", [(2, 1.5), (3, 2.0)])
def test_thread_groups_hold_each_drawing_in_one_column_unshifted_on_top(built, bars, pen):
    _, index = built
    group = _group(index, bars)

    assert group["thread_dots"] == pen
    assert [(col["top"]["drawing"], col["top"]["shift_dots"],
             col["bottom"]["drawing"], col["bottom"]["shift_dots"])
            for col in group["columns"]] == [(sid, 0.0, sid, 0.5) for sid in THREAD_DRAWINGS]


@pytest.mark.parametrize("bars", [2, 3])
def test_thread_bottom_cells_move_the_drawing_half_a_printed_dot_down_and_nothing_else(
        built, bars):
    out, index = built

    for col in _group(index, bars)["columns"]:
        base_svg = (out / col["top"]["svg"]).read_text()
        shifted_svg = (out / col["bottom"]["svg"]).read_text()
        x, y, w, h = _view_box(base_svg)
        scale = min(SLOT_W_MM / w, SLOT_H_MM / h)

        sx, sy, sw, sh = _view_box(shifted_svg)
        assert (sx, sw, sh) == (x, w, h), col["bottom"]["svg"]
        assert (y - sy) * scale == pytest.approx(0.5 * DOT_MM, abs=1e-6), col["bottom"]["svg"]
        strip_box = re.compile(r'viewBox="[^"]*"')
        assert strip_box.sub("", shifted_svg, 1) == strip_box.sub("", base_svg, 1)


@pytest.mark.parametrize("bars", [2, 3])
def test_thread_top_cells_differ_from_the_served_drawing_only_by_a_thread_group(built, bars):
    out, index = built
    group = _group(index, bars)

    for col in group["columns"]:
        svg = (out / col["top"]["svg"]).read_text()
        served = (SERVED / f"{col['top']['drawing']}.svg").read_text()
        thread = _layer(svg, "Thread")
        visible = float(_layer(svg, "Visible").get("stroke-width"))
        assert thread is not None, col["top"]["svg"]
        assert float(thread.get("stroke-width")) == pytest.approx(
            dots_to_drawing_mm(group["thread_dots"], visible), abs=1e-3)
        assert len(_THREAD_GROUP.findall(svg)) == 1
        assert _THREAD_GROUP.sub("", svg) == served, col["top"]["svg"]


@pytest.mark.parametrize("bars", [1, 2, 3])
def test_every_fitted_pair_fits_the_tape_height_with_half_a_millimetre_between(built, bars):
    out, index = built

    for col in _group(index, bars)["columns"]:
        heights = [_fitted_height_mm((out / cell["svg"]).read_text())
                   for cell in (col["top"], col["bottom"]) if cell]
        assert sum(heights) + 0.5 <= SLOT_H_MM, col


@pytest.mark.parametrize("bars", [4, 5])
def test_mark_groups_hold_one_mark_per_column_small_head_on_top(built, bars):
    _, index = built
    group = _group(index, bars)

    assert [(col["top"]["drawing"], col["top"]["head_dots"],
             col["bottom"]["drawing"], col["bottom"]["head_dots"])
            for col in group["columns"]] == [(kind, 27.1, kind, 38.0) for kind in MARKS]


def test_group_5_names_the_full_cross_in_its_label_and_every_variant(built):
    _, index = built
    group = _group(index, 5)

    assert "full centre-line cross" in group["label"]
    for cell in _cells(group):
        assert cell["variant"] == f"head {cell['head_dots']} dots, full centre-line cross"
    assert all("cross" not in cell["variant"] for cell in _cells(_group(index, 4)))


def _points(path_d: str) -> list[tuple[float, float]]:
    nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", path_d)]
    return list(zip(nums[0::2], nums[1::2]))


def _head_radius_mm(svg_text: str) -> float:
    visible = _layer(svg_text, "Visible")
    paths = [el for el in visible if el.tag.rsplit("}", 1)[-1] == "path"]
    return max(math.hypot(x, y) for p in paths for x, y in _points(p.get("d")))


@pytest.mark.parametrize("bars", [4, 5])
def test_mark_cells_keep_their_true_size_with_the_head_circle_in_printed_dots(built, bars):
    out, index = built

    for cell in _cells(_group(index, bars)):
        svg = (out / cell["svg"]).read_text()
        root = ET.fromstring(svg)
        x, y, w, h = _view_box(svg)
        assert root.get("width") == f"{w}mm" and root.get("height") == f"{h}mm", cell["svg"]
        assert (x + w / 2, y + h / 2) == pytest.approx((0.0, 0.0), abs=1e-3)
        stub_reach = (cell["head_dots"] / 2 + batch.MARK_STUB_DOTS) * DOT_MM
        assert stub_reach < w / 2 < stub_reach + 2.5 * DOT_MM, cell["svg"]
        assert _head_radius_mm(svg) == pytest.approx(cell["head_dots"] * DOT_MM / 2, abs=1e-3)


@pytest.mark.parametrize("bars", [4, 5])
def test_mark_pairs_fit_the_tape_height_with_half_a_millimetre_between(built, bars):
    out, index = built

    for col in _group(index, bars)["columns"]:
        heights = [_view_box((out / col[row]["svg"]).read_text())[3] for row in ("top", "bottom")]
        assert sum(heights) + 0.5 <= SLOT_H_MM, col


def _layer_ids(svg_text: str) -> list[str]:
    return [g.get("id") for g in ET.fromstring(svg_text).iter()
            if g.tag.rsplit("}", 1)[-1] == "g" and g.get("id")]


def _center_lines(svg_text: str) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    return [((float(el.get("x1")), float(el.get("y1"))), (float(el.get("x2")), float(el.get("y2"))))
            for el in _layer(svg_text, "Center") if el.tag.rsplit("}", 1)[-1] == "line"]


def test_group_4_cells_are_unchanged_byte_for_byte(built):
    out, index = built
    cells = b"".join((out / cell["svg"]).read_bytes() for cell in _cells(_group(index, 4)))

    # The 8 stub cells as first printed, in tape order (build e13fa4e).
    assert hashlib.sha256(cells).hexdigest() == (
        "a151209215c6347a3f60935f72ad98f1b1013495790ec255aacdc9c593afe61a")


def test_group_4_centre_lines_stay_outside_the_head(built):
    out, index = built

    for cell in _cells(_group(index, 4)):
        svg = (out / cell["svg"]).read_text()
        r = cell["head_dots"] * DOT_MM / 2
        assert min(math.hypot(*p) for line in _center_lines(svg) for p in line) == (
            pytest.approx(r, abs=1e-3)), cell["svg"]


def test_group_5_centre_lines_cross_the_head_through_its_centre_on_both_axes(built):
    out, index = built

    for cell in _cells(_group(index, 5)):
        svg = (out / cell["svg"]).read_text()
        reach = (cell["head_dots"] / 2 + batch.MARK_STUB_DOTS) * DOT_MM
        lines = _center_lines(svg)
        assert all(a[0] == b[0] == 0 or a[1] == b[1] == 0 for a, b in lines), cell["svg"]
        for ux, uy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            arm = sorted((a[0] * ux + a[1] * uy, b[0] * ux + b[1] * uy) for a, b in lines
                         if (a[0] * uy - a[1] * ux, b[0] * uy - b[1] * ux) == (0, 0)
                         and max(a[0] * ux + a[1] * uy, b[0] * ux + b[1] * uy) > 0)
            assert arm[0][0] == pytest.approx(0.0, abs=1e-3), (cell["svg"], ux, uy)
            assert max(t for dash in arm for t in dash) == pytest.approx(reach, abs=1e-3)
            assert len(arm) > 1, (cell["svg"], ux, uy)


def test_group_5_cells_differ_from_their_group_4_cell_only_in_the_centre_lines(built):
    out, index = built
    center = re.compile(r'\n *<g [^>]*id="Center">.*?</g>', re.S)

    for stubs, cross in zip(_cells(_group(index, 4)), _cells(_group(index, 5))):
        stub_svg = (out / stubs["svg"]).read_text()
        cross_svg = (out / cross["svg"]).read_text()
        assert (cross["drawing"], cross["head_dots"]) == (stubs["drawing"], stubs["head_dots"])
        assert center.sub("", cross_svg) == center.sub("", stub_svg), cross["svg"]
        assert cross_svg != stub_svg, cross["svg"]


@pytest.mark.parametrize("kind, served", [("slot", "din84"), ("cross", "iso7045"),
                                          ("hex_socket", "iso4762"), ("hexalobular", "iso14579")])
def test_mark_cells_paint_their_layers_in_the_served_drawing_order(built, kind, served):
    out, index = built
    served_order = _layer_ids((SERVED / f"{served}.svg").read_text())

    for bars in (4, 5):
        for cell in _cells(_group(index, bars)):
            if cell["drawing"] == kind:
                assert _layer_ids((out / cell["svg"]).read_text()) == served_order, cell["svg"]


@pytest.mark.parametrize("head_dots", [27.1, 38.0])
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


@pytest.mark.parametrize("full_cross", [False, True])
@pytest.mark.parametrize("kind", MARKS)
def test_marks_are_drawn_through_the_drive_mark_module(tmp_path, monkeypatch, kind, full_cross):
    calls = []

    def spy(real):
        def wrapped(mark, dot):
            calls.append((real.__name__, mark, dot))
            return real(mark, dot)
        return wrapped

    monkeypatch.setattr(batch, "mark_polygons", spy(batch.mark_polygons))
    monkeypatch.setattr(batch, "mark_outlines", spy(batch.mark_outlines))
    batch.render_mark(kind, 27.1, tmp_path / "mark.svg", full_cross=full_cross)

    assert sorted(name for name, _, _ in calls) == ["mark_outlines", "mark_polygons"]
    for _, mark, dot in calls:
        assert mark == DriveMark(kind, pytest.approx(27.1 * DOT_MM))
        assert dot == pytest.approx(DOT_MM)


def test_filled_and_outlined_marks_land_on_their_layers(tmp_path):
    for kind, layer in [("slot", "Solid"), ("cross", "Solid"), ("hexalobular", "Solid"),
                        ("hex_socket", "Visible")]:
        out = tmp_path / f"{kind}.svg"
        batch.render_mark(kind, 27.1, out)
        svg = out.read_text()
        paths = [el for el in _layer(svg, layer) if el.tag.rsplit("}", 1)[-1] == "path"]
        expected = 2 if layer == "Visible" else 1  # the head circle shares Visible
        assert len(paths) == expected, kind
        if layer == "Visible":
            assert _layer(svg, "Solid") is None
