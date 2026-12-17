"""Render the cells of the batch A print test, one tape strip for the driven screws.

The strip is one row: each column holds one cell, alone and vertically centred in the 10 mm
printable height, as a drawing sits on a 35 x 12 mm label. Group 1 is the 19 drawings as they
would ship; groups 2 and 3 are three drawings with thread lines at 1.5 and 2.0 dots, each
drawing followed by a copy half a dot lower. Groups 4 to 6 are the four head-view drive marks
on bare heads at true printed size, each mark once, on the smallest head it prints on in
group 1: group 4 with the shipped centre-line stubs, group 5 with a full centre-line cross
through the head, group 6 with no head-view centre lines. This step writes one SVG per cell and an
index.json naming every cell, its size and its top in dots; the strip is composed by
catalog/qa/build-print-test-batch-a.mjs.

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

PNG = "strip-batch-a-360dpi.png"

# One run per family, in tape order; within a family the order of the dimension data.
SHIPPED = (
    ("slotted_screw", ("din84", "din85", "din963", "din964", "iso7045", "iso7046", "iso7047")),
    ("socket_screw", ("iso4762", "iso14579", "din6912", "din7984", "iso14580", "din7991",
                      "iso7380")),
    ("set_screw", ("din913", "din914", "din915", "din916")),
    ("shoulder_screw", ("iso7379",)),
)
THREAD_DRAWINGS = ("iso4762", "din916", "iso7379")
THREAD_PENS = (1.5, 2.0)
# Which dot rows a thin horizontal line prints on depends on where it falls on the dot grid,
# and the app's placement fixes no phase. Shifts 0 and 0.5 dot bracket the 1-row and 2-row cases.
THREAD_SHIFT_DOTS = (0.0, 0.5)
MARKS = ("slot", "cross", "hex_socket", "hexalobular")
STUBS, FULL_CROSS, NO_LINES = "stubs", "full cross", "none"
# Group 4, 5 and 6 in tape order, with the words their labels and variants use.
CENTRE_LINE_VARIANTS = ((STUBS, "centre-line stubs"), (FULL_CROSS, "full centre-line cross"),
                        (NO_LINES, "no head-view centre lines"))

_DOT_MM = 25.4 / render.PRINT_DPI
# The strip image is the printable height in whole dots, as print-strip.mjs makes it.
STRIP_H_DOTS = round(render.LABEL_SLOT_H_MM / _DOT_MM)


def _tag(value: float) -> str:
    return f"{value:.1f}".replace(".", "_")


def _render_drawing(entry: dict, path: Path, thread_dots: float | None = None) -> None:
    render_two_views(build_part(entry["family"], entry["shape"]),
                     preset_for_hardware_type(entry["hardwareType"]), str(path),
                     views=simplified_views(entry["family"], entry["shape"]),
                     thread_dots=thread_dots)


def _view_box(path: Path) -> tuple[float, ...]:
    return tuple(float(v) for v in
                 re.search(r'viewBox="([^"]+)"', path.read_text()).group(1).split())


def _slot_fit_mm(path: Path) -> list[float]:
    """The drawing's size in the label slot, fitted contain-style as the app does."""
    _, _, w, h = _view_box(path)
    scale = min(render.LABEL_SLOT_W_MM / w, render.LABEL_SLOT_H_MM / h)
    return [round(w * scale, 6), round(h * scale, 6)]


def _placed(cell: dict, size_mm: list[float]) -> dict:
    """``cell`` with its size on the strip and the whole dot its top sits on: centred in the
    tape height, so a half-dot copy at the same top prints exactly half a dot lower."""
    top = round((STRIP_H_DOTS - size_mm[1] / _DOT_MM) / 2)
    return {**cell, "size_mm": size_mm, "top_dots": top}


def _shift_down(path: Path, dots: float) -> None:
    """Move the drawing ``dots`` printed dots down in its slot by lowering the view box y.
    The contain fit reads only the view box size, so the scale stays the same."""
    text = path.read_text()
    match = re.search(r'viewBox="([^"]+)"', text)
    x, y, w, h = match.group(1).split()
    scale = min(render.LABEL_SLOT_W_MM / float(w), render.LABEL_SLOT_H_MM / float(h))
    shifted_y = float(y) - dots * _DOT_MM / scale
    path.write_text(text.replace(match.group(0), f'viewBox="{x} {shifted_y:.6f} {w} {h}"', 1))


def _head_arms(centre_lines: str, head: tuple[float, ...]) -> list:
    """Centre-line arms of a head view, as the renderer draws them: the shipped stubs of a
    simplified drawing, the full cross of a plain head view, or none."""
    if centre_lines == STUBS:
        return render._head_view_stubs(head, render.HEAD_STUB_DOTS * _DOT_MM)
    if centre_lines == FULL_CROSS:
        return render._centerline_coords(head, render.CENTER_OVERHANG_DOTS * _DOT_MM, cross=True)
    if centre_lines == NO_LINES:
        return []
    raise ValueError(f"unknown centre lines {centre_lines!r}")


def render_mark(kind: str, head_dots: float, path: Path, centre_lines: str = STUBS) -> None:
    """A head view at true size: a head circle of ``head_dots`` printed dots with its drive mark
    and the ``centre_lines`` of ``_head_arms``, drawn by the renderer's own pieces with the
    shipped pens and lengths. With no centre lines no Center layer is written. The SVG is sized
    in mm to its ink, so the composer places it unscaled."""
    dot = _DOT_MM
    visible = render.VISIBLE_DOTS * dot
    mark = DriveMark(kind, head_dots * dot)
    r = mark.head_d / 2.0
    circle = render._to_polylines([Edge.make_circle(r)], ARC_TOLERANCE_DOTS * dot)
    lines = [Polyline((a[0], a[1], 0), (b[0], b[1], 0))
             for start, end in _head_arms(centre_lines, (-r, -r, r, r))
             for a, b in render._chain_dashes(start, end, visible)]
    polygons = mark_polygons(mark, dot)

    exporter = ExportSVG(unit=Unit.MM, precision=3, margin=0.0)
    exporter.add_layer("Visible", line_weight=visible, line_type=LineType.CONTINUOUS)
    exporter.add_shape(circle + render._stroked(mark_outlines(mark, dot)), layer="Visible")
    if lines:
        exporter.add_layer("Center", line_color=render.CENTERLINE_COLOR,
                           line_weight=render.CENTER_DOTS * dot, line_type=LineType.CONTINUOUS)
        exporter.add_shape(lines, layer="Center")
    if polygons:
        exporter.add_layer("Solid", fill_color=render.SOLID_COLOR, line_color=None)
        exporter.add_shape(render._filled(polygons), layer="Solid")
    exporter.write(str(path))


def _front_mark(entry: dict) -> DriveMark:
    return simplified_views(entry["family"], entry["shape"]).front_mark


def printed_head_dots(entry: dict, svg_path: Path) -> float:
    """Head diameter of a written drawing in printed dots on the reference slot: its drive
    mark's head, which render_two_views checks against the drawn head view, at the slot's
    contain fit of the drawing's view box."""
    _, _, w, h = _view_box(svg_path)
    scale = min(render.LABEL_SLOT_W_MM / w, render.LABEL_SLOT_H_MM / h)
    return round(_front_mark(entry).head_d * scale / _DOT_MM, 3)


def smallest_head(cells: list[dict], kind: str) -> tuple[float, list[str]]:
    """The smallest printed head among the ``cells`` whose drive mark is ``kind``, and the
    drawings that print it."""
    heads = [cell["head_dots"] for cell in cells if cell["mark"] == kind]
    if not heads:
        raise ValueError(f"no shipped drawing has a {kind} mark")
    smallest = min(heads)
    return smallest, sorted(c["drawing"] for c in cells
                            if c["mark"] == kind and c["head_dots"] == smallest)


def _columns(cells: list[dict]) -> list[dict]:
    """Number the cells left to right, one cell per column."""
    return [{"column": n, **cell} for n, cell in enumerate(cells, start=1)]


def build(out_dir: Path) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    entries = _load_dimensions("catalog/dimensions")
    groups = []

    shipped = []
    for family, drawings in SHIPPED:
        for sid in drawings:
            name = f"drawing__{sid}.svg"
            _render_drawing(entries[sid], out_dir / name)
            shipped.append(_placed({"svg": name, "drawing": sid, "family": family,
                                    "variant": "as served",
                                    "mark": _front_mark(entries[sid]).kind,
                                    "head_dots": printed_head_dots(entries[sid], out_dir / name)},
                                   _slot_fit_mm(out_dir / name)))
    groups.append({"label": "batch A drawings as they would ship", "layout": "fit",
                   "cells": _columns(shipped)})

    for pen in THREAD_PENS:
        variant = f"thread lines {pen} dots"
        cells = []
        for sid in THREAD_DRAWINGS:
            for shift in THREAD_SHIFT_DOTS:
                stem = f"thread__{sid}__{_tag(pen)}"
                name = f"{stem}.svg" if shift == 0 else f"{stem}__shift{_tag(shift)}.svg"
                _render_drawing(entries[sid], out_dir / name, thread_dots=pen)
                if shift:
                    _shift_down(out_dir / name, shift)
                cells.append(_placed({"svg": name, "drawing": sid, "variant": variant,
                                      "shift_dots": shift}, _slot_fit_mm(out_dir / name)))
        groups.append({"label": variant, "layout": "fit", "thread_dots": pen,
                       "cells": _columns(cells)})

    heads = {kind: smallest_head(shipped, kind) for kind in MARKS}
    line_dots = {STUBS: render.HEAD_STUB_DOTS, FULL_CROSS: render.CENTER_OVERHANG_DOTS,
                 NO_LINES: None}
    for centre_lines, note in CENTRE_LINE_VARIANTS:
        cells = []
        for kind in MARKS:
            head_dots, head_drawings = heads[kind]
            name = f"mark__{kind}__{centre_lines.replace(' ', '_')}.svg"
            render_mark(kind, head_dots, out_dir / name, centre_lines=centre_lines)
            _, _, w, h = _view_box(out_dir / name)
            cells.append(_placed({"svg": name, "drawing": kind, "head_dots": head_dots,
                                  "head_drawings": head_drawings,
                                  "variant": f"head {head_dots:.1f} dots, {note}"}, [w, h]))
        groups.append({"label": f"head-view drive marks at true size, {note}",
                       "layout": "true size", "centre_lines": centre_lines,
                       "centre_line_dots": line_dots[centre_lines],
                       "cells": _columns(cells)})

    index = {
        "dpi": render.PRINT_DPI,
        "png": PNG,
        "reading": ("one row: groups left to right, group n introduced by n solid bars; in a "
                    "group the cells left to right, one per column"),
        "groups": [{"bars": bars, **group} for bars, group in enumerate(groups, start=1)],
    }
    (out_dir / "index.json").write_text(json.dumps(index, indent=2) + "\n")
    return index


def main() -> None:
    print(json.dumps(build(OUT_DIR), indent=2))


if __name__ == "__main__":
    main()
