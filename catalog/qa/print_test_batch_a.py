"""Render the cells of the batch A print test: three tape strips for the driven screws.

Strip A is the 19 drawings as they would ship, strip B five of them with thread lines at three
pens (each drawing at two sub-dot phases), strip C the four head-view drive marks on a bare
head circle at true printed size. This step writes one SVG per cell and an index.json naming
every cell; the strips themselves are composed by catalog/qa/build-print-test-batch-a.mjs.

Usage (inside the pinned container):
    ./catalog/run python -m catalog.qa.print_test_batch_a
"""
import json
import re
from pathlib import Path

from build123d import Edge, ExportSVG, LineType, Polyline, Unit

from catalog import render
from catalog.build_catalog import _load_dimensions
from catalog.drive_marks import ARC_TOLERANCE_DOTS, DriveMark, mark_outlines, mark_polygons
from catalog.models._registry import build_part, simplified_views
from catalog.render import preset_for_hardware_type, render_two_views

OUT_DIR = Path("catalog/out/print-test/batch-a")

# One group per family, in bar order; within a family the order of the dimension data.
STRIP_A = (
    ("slotted_screw", ("din84", "din85", "din963", "din964", "iso7045", "iso7046", "iso7047")),
    ("socket_screw", ("iso4762", "iso14579", "din6912", "din7984", "iso14580", "din7991",
                      "iso7380")),
    ("set_screw", ("din913", "din914", "din915", "din916")),
    ("shoulder_screw", ("iso7379",)),
)
STRIP_B_DRAWINGS = ("iso7045", "iso4762", "din7984", "din916", "iso7379")
STRIP_B_PENS = (None, 1.5, 2.0, 2.5)
# Which dot rows a thin horizontal line prints on depends on where it falls on the dot grid,
# and the app's placement fixes no phase. Shifts 0 and 0.5 dot bracket the 1-row and 2-row cases.
STRIP_B_SHIFT_DOTS = (0.0, 0.5)
STRIP_C_MARKS = ("slot", "cross", "hex_socket", "hexalobular")
# 27.1 is the smallest printed head of the 19 drawings (iso4762), 38 about the median (37.6).
STRIP_C_HEAD_DOTS = (27.1, 38.0)
# The head-view stub overhang iso4762 prints next to its 27.1-dot head (5.76 mm at 0.663 mm/dot).
STRIP_C_STUB_DOTS = 8.7

_DOT_MM = 25.4 / render.PRINT_DPI


def _tag(value: float) -> str:
    return f"{value:.1f}".replace(".", "_")


def _render_drawing(entry: dict, path: Path, thread_dots: float | None = None) -> None:
    render_two_views(build_part(entry["family"], entry["shape"]),
                     preset_for_hardware_type(entry["hardwareType"]), str(path),
                     views=simplified_views(entry["family"], entry["shape"]),
                     thread_dots=thread_dots)


def _fill_label_slot(path: Path) -> None:
    """Set the view box to the label's image slot centred on the head, so the app's contain fit
    leaves the cell at scale 1 and every printed dot is a real one."""
    w, h = render.LABEL_SLOT_W_MM, render.LABEL_SLOT_H_MM
    svg, count = re.subn(
        r'<svg width="[^"]*" height="[^"]*" viewBox="[^"]*"',
        f'<svg width="{w}mm" height="{h}mm" viewBox="{-w / 2} {-h / 2} {w} {h}"',
        path.read_text(), count=1)
    if count != 1:
        raise ValueError(f"{path} has no root svg size to replace")
    path.write_text(svg)


def _shift_down(path: Path, dots: float) -> None:
    """Move the drawing ``dots`` printed dots down in the label slot by lowering the view box y.
    The contain fit reads only the view box size, so the scale stays the same."""
    text = path.read_text()
    match = re.search(r'viewBox="([^"]+)"', text)
    x, y, w, h = match.group(1).split()
    scale = min(render.LABEL_SLOT_W_MM / float(w), render.LABEL_SLOT_H_MM / float(h))
    shifted_y = float(y) - dots * _DOT_MM / scale
    path.write_text(text.replace(match.group(0), f'viewBox="{x} {shifted_y:.6f} {w} {h}"', 1))


def render_mark(kind: str, head_dots: float, path: Path) -> None:
    """A head view at true size: a head circle of ``head_dots`` printed dots with its drive mark
    and centre-line stubs, drawn by the renderer's own pieces with the shipped pens."""
    dot = _DOT_MM
    visible = render.VISIBLE_DOTS * dot
    mark = DriveMark(kind, head_dots * dot)
    r = mark.head_d / 2.0
    circle = render._to_polylines([Edge.make_circle(r)], ARC_TOLERANCE_DOTS * dot)
    stubs = [Polyline((a[0], a[1], 0), (b[0], b[1], 0))
             for start, end in render._head_view_stubs((-r, -r, r, r), STRIP_C_STUB_DOTS * dot)
             for a, b in render._chain_dashes(start, end, visible)]
    polygons = mark_polygons(mark, dot)

    exporter = ExportSVG(unit=Unit.MM, precision=3, margin=0.0)
    exporter.add_layer("Visible", line_weight=visible, line_type=LineType.CONTINUOUS)
    exporter.add_layer("Center", line_color=render.CENTERLINE_COLOR,
                       line_weight=render.CENTER_DOTS * dot, line_type=LineType.CONTINUOUS)
    exporter.add_shape(circle + render._stroked(mark_outlines(mark, dot)), layer="Visible")
    exporter.add_shape(stubs, layer="Center")
    if polygons:
        exporter.add_layer("Solid", fill_color=render.SOLID_COLOR, line_color=None)
        exporter.add_shape(render._filled(polygons), layer="Solid")
    exporter.write(str(path))
    _fill_label_slot(path)


def build(out_dir: Path) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    entries = _load_dimensions("catalog/dimensions")

    strip_a = []
    for bars, (family, drawings) in enumerate(STRIP_A, start=1):
        cells = []
        for sid in drawings:
            name = f"a__{sid}.svg"
            _render_drawing(entries[sid], out_dir / name)
            cells.append({"svg": name, "drawing": sid, "variant": "as served"})
        strip_a.append({"bars": bars, "label": family, "family": family, "cells": cells})

    strip_b = []
    for bars, pen in enumerate(STRIP_B_PENS, start=1):
        variant = "no thread lines" if pen is None else f"thread lines {pen} dots"
        cells = []
        for sid in STRIP_B_DRAWINGS:
            stem = f"b__{sid}__{'none' if pen is None else _tag(pen)}"
            for shift in STRIP_B_SHIFT_DOTS:
                name = f"{stem}.svg" if shift == 0 else f"{stem}__shift{_tag(shift)}.svg"
                _render_drawing(entries[sid], out_dir / name, thread_dots=pen)
                if shift:
                    _shift_down(out_dir / name, shift)
                cells.append({"svg": name, "drawing": sid, "variant": variant,
                              "shift_dots": shift})
        strip_b.append({"bars": bars, "label": variant, "thread_dots": pen, "cells": cells})

    strip_c = []
    for bars, head_dots in enumerate(STRIP_C_HEAD_DOTS, start=1):
        variant = f"head {head_dots} dots"
        cells = []
        for kind in STRIP_C_MARKS:
            name = f"c__{kind}__{_tag(head_dots)}.svg"
            render_mark(kind, head_dots, out_dir / name)
            cells.append({"svg": name, "drawing": kind, "variant": variant})
        strip_c.append({"bars": bars, "label": variant, "head_dots": head_dots, "cells": cells})

    index = {
        "dpi": render.PRINT_DPI,
        "strips": [
            {"id": "a", "png": "strip-a-360dpi.png",
             "title": "batch A drawings as they would ship", "groups": strip_a},
            {"id": "b", "png": "strip-b-360dpi.png",
             "title": "thread lines, one group per pen", "groups": strip_b},
            {"id": "c", "png": "strip-c-360dpi.png",
             "title": "head-view drive marks at true size", "groups": strip_c},
        ],
    }
    (out_dir / "index.json").write_text(json.dumps(index, indent=2) + "\n")
    return index


def main() -> None:
    print(json.dumps(build(OUT_DIR), indent=2))


if __name__ == "__main__":
    main()
