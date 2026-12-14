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
_THREAD_GROUP = re.compile(r'\n *<g [^>]*id="Thread">.*?</g>', re.S)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("batch-a")
    index = batch.build(out)
    return out, index


def _strip(index: dict, strip_id: str) -> dict:
    (strip,) = [s for s in index["strips"] if s["id"] == strip_id]
    return strip


def _cells(strip: dict) -> list[dict]:
    return [cell for group in strip["groups"] for cell in group["cells"]]


def _layer(svg_text: str, layer_id: str):
    for g in ET.fromstring(svg_text).iter():
        if g.tag.rsplit("}", 1)[-1] == "g" and g.get("id") == layer_id:
            return g
    return None


def test_build_writes_the_index_and_one_svg_per_cell_and_nothing_else(built):
    out, index = built

    assert json.loads((out / "index.json").read_text()) == index
    cells = [cell["svg"] for strip in index["strips"] for cell in _cells(strip)]
    assert len(cells) == len(set(cells))
    assert sorted(p.name for p in out.iterdir()) == sorted(cells + ["index.json"])
    assert [s["id"] for s in index["strips"]] == ["a", "b", "c"]
    assert [s["png"] for s in index["strips"]] == [
        "strip-a-360dpi.png", "strip-b-360dpi.png", "strip-c-360dpi.png"]


def test_every_group_is_numbered_by_its_bars_from_one(built):
    _, index = built

    for strip in index["strips"]:
        assert [g["bars"] for g in strip["groups"]] == list(range(1, len(strip["groups"]) + 1))
        assert all(g["label"] and g["cells"] for g in strip["groups"])
        assert all(cell["drawing"] and cell["variant"] for cell in _cells(strip))


def test_strip_a_holds_every_batch_a_base_drawing_grouped_by_family(built):
    _, index = built
    standards = json.loads((SERVED / "manifest.json").read_text())["standards"]
    families = ["slotted_screw", "socket_screw", "set_screw", "shoulder_screw"]
    strip = _strip(index, "a")

    assert [g["family"] for g in strip["groups"]] == families
    for group in strip["groups"]:
        expected = {sid for sid, entry in standards.items()
                    if entry["family"] == group["family"] and "alias_of" not in entry}
        drawings = [cell["drawing"] for cell in group["cells"]]
        assert sorted(drawings) == sorted(expected)
    assert len(_cells(strip)) == 19


def test_strip_a_cells_are_the_served_drawings_byte_for_byte(built):
    out, index = built

    for cell in _cells(_strip(index, "a")):
        served = (SERVED / f"{cell['drawing']}.svg").read_bytes()
        assert (out / cell["svg"]).read_bytes() == served, cell["svg"]


def test_strip_b_groups_are_the_pens_over_the_same_five_drawings(built):
    _, index = built
    strip = _strip(index, "b")

    assert [g["thread_dots"] for g in strip["groups"]] == [None, 1.5, 2.0, 2.5]
    for group in strip["groups"]:
        assert [(cell["drawing"], cell["shift_dots"]) for cell in group["cells"]] == [
            (sid, shift) for sid in ("iso7045", "iso4762", "din7984", "din916", "iso7379")
            for shift in (0.0, 0.5)]


def _unshifted(group: dict) -> list[dict]:
    return [cell for cell in group["cells"] if cell["shift_dots"] == 0.0]


def _view_box(svg_text: str) -> list[float]:
    return [float(v) for v in ET.fromstring(svg_text).get("viewBox").split()]


def test_strip_b_shifted_cells_move_the_drawing_half_a_printed_dot_down_and_nothing_else(built):
    out, index = built

    for group in _strip(index, "b")["groups"]:
        cells = group["cells"]
        for base, shifted in zip(cells[0::2], cells[1::2]):
            assert (base["drawing"], shifted["shift_dots"]) == (shifted["drawing"], 0.5)
            base_svg = (out / base["svg"]).read_text()
            shifted_svg = (out / shifted["svg"]).read_text()
            x, y, w, h = _view_box(base_svg)
            scale = min(11.4 / w, 10.0 / h)  # the contain fit into the label slot

            sx, sy, sw, sh = _view_box(shifted_svg)
            assert (sx, sw, sh) == (x, w, h), shifted["svg"]
            assert (y - sy) * scale == pytest.approx(0.5 * DOT_MM, abs=1e-6), shifted["svg"]
            strip_box = re.compile(r'viewBox="[^"]*"')
            assert strip_box.sub("", shifted_svg, 1) == strip_box.sub("", base_svg, 1)


def test_strip_b_cells_without_thread_lines_are_the_served_drawings(built):
    out, index = built
    (none,) = [g for g in _strip(index, "b")["groups"] if g["thread_dots"] is None]

    for cell in _unshifted(none):
        served = (SERVED / f"{cell['drawing']}.svg").read_bytes()
        assert (out / cell["svg"]).read_bytes() == served, cell["svg"]


def test_strip_b_thread_cells_differ_from_the_served_drawing_only_by_a_thread_group(built):
    out, index = built
    pens = [g for g in _strip(index, "b")["groups"] if g["thread_dots"] is not None]

    for group in pens:
        for cell in _unshifted(group):
            svg = (out / cell["svg"]).read_text()
            served = (SERVED / f"{cell['drawing']}.svg").read_text()
            thread = _layer(svg, "Thread")
            visible = float(_layer(svg, "Visible").get("stroke-width"))
            assert thread is not None, cell["svg"]
            assert float(thread.get("stroke-width")) == pytest.approx(
                dots_to_drawing_mm(group["thread_dots"], visible), abs=1e-3)
            assert len(_THREAD_GROUP.findall(svg)) == 1
            assert _THREAD_GROUP.sub("", svg) == served, cell["svg"]


def test_strip_c_groups_are_the_head_sizes_over_the_four_marks(built):
    _, index = built
    strip = _strip(index, "c")

    assert [g["head_dots"] for g in strip["groups"]] == [27.1, 38.0]
    for group in strip["groups"]:
        assert [cell["drawing"] for cell in group["cells"]] == [
            "slot", "cross", "hex_socket", "hexalobular"]


def test_strip_c_cells_fill_the_label_slot_so_they_print_at_true_size(built):
    out, index = built

    for cell in _cells(_strip(index, "c")):
        root = ET.fromstring((out / cell["svg"]).read_text())
        assert root.get("width") == "11.4mm"
        assert root.get("height") == "10.0mm"
        assert [float(v) for v in root.get("viewBox").split()] == [-5.7, -5.0, 11.4, 10.0]


def _points(path_d: str) -> list[tuple[float, float]]:
    nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", path_d)]
    return list(zip(nums[0::2], nums[1::2]))


@pytest.mark.parametrize("head_dots", [27.1, 38.0])
def test_strip_c_head_circle_and_pens_are_at_the_printed_dot_size(tmp_path, head_dots):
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


@pytest.mark.parametrize("kind", ["slot", "cross", "hex_socket", "hexalobular"])
def test_strip_c_marks_are_drawn_through_the_drive_mark_module(tmp_path, monkeypatch, kind):
    calls = []

    def spy(real):
        def wrapped(mark, dot):
            calls.append((real.__name__, mark, dot))
            return real(mark, dot)
        return wrapped

    monkeypatch.setattr(batch, "mark_polygons", spy(batch.mark_polygons))
    monkeypatch.setattr(batch, "mark_outlines", spy(batch.mark_outlines))
    batch.render_mark(kind, 27.1, tmp_path / "mark.svg")

    assert sorted(name for name, _, _ in calls) == ["mark_outlines", "mark_polygons"]
    for _, mark, dot in calls:
        assert mark == DriveMark(kind, pytest.approx(27.1 * DOT_MM))
        assert dot == pytest.approx(DOT_MM)


def test_strip_c_filled_and_outlined_marks_land_on_their_layers(tmp_path):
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
