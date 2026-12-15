"""Guards on the centre lines of every committed base drawing, measured in printed dots."""
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from catalog.render import LABEL_SLOT_H_MM, LABEL_SLOT_W_MM, PRINT_DPI, VIEW_CLEARANCE_DOTS

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "catalog/out"
_DOT_MM = 25.4 / PRINT_DPI
_NUM = r"-?\d+(?:\.\d+)?"
# Coordinates are stored to 3 decimals: rounding both tips moves the white by up to 0.011 dot on
# din472, the drawing printed largest (10.45 dots per drawing mm, measured 2026-12-15).
_DOT_TOLERANCE = 0.02
_OUTLINE_LAYERS = ("Visible", "Hidden", "Solid")


def _base_drawings() -> list[str]:
    standards = json.loads((OUT / "manifest.json").read_text())["standards"]
    return sorted(entry["svg"] for entry in standards.values() if "alias_of" not in entry)


def _layers(root) -> dict:
    return {g.get("id"): g for g in root.iter()
            if g.tag.rsplit("}", 1)[-1] == "g" and g.get("id")}


def _polylines(group) -> list[list[tuple[float, float]]]:
    if group is None:
        return []
    shapes = []
    for el in group:
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "line":
            shapes.append([(float(el.get("x1")), float(el.get("y1"))),
                           (float(el.get("x2")), float(el.get("y2")))])
        elif tag == "path":
            for sub in re.split(r"(?=M)", el.get("d")):
                points = [(float(x), float(y))
                          for x, y in re.findall(rf"({_NUM})[ ,]+({_NUM})", sub)]
                if points:
                    shapes.append(points)
    return shapes


def _box(points) -> tuple[float, float, float, float]:
    xs, ys = [x for x, _ in points], [y for _, y in points]
    return min(xs), min(ys), max(xs), max(ys)


def _printed_dots_per_mm(svg_text: str) -> float:
    w, h = (float(v) for v in re.search(
        rf'viewBox="{_NUM} {_NUM} ({_NUM}) ({_NUM})"', svg_text).groups())
    return min(LABEL_SLOT_W_MM / w, LABEL_SLOT_H_MM / h) / _DOT_MM


def _two_views(svg_text: str):
    """Outline boxes of the head and side view, and the Center segments of each.

    The outlines cover two separate spans of x; a Center segment belongs to the span its
    middle lies on the side of.
    """
    layers = _layers(ET.fromstring(svg_text))
    shapes = [s for name in _OUTLINE_LAYERS for s in _polylines(layers.get(name))]
    spans = sorted((min(x for x, _ in s), max(x for x, _ in s)) for s in shapes)
    merged = [list(spans[0])]
    for lo, hi in spans[1:]:
        if lo <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], hi)
        else:
            merged.append([lo, hi])
    assert len(merged) == 2, f"expected two views, found {len(merged)} spans of outline"
    split = (merged[0][1] + merged[1][0]) / 2
    centre = _polylines(layers["Center"])
    return (_box([p for s in shapes for p in s if p[0] < split]),
            _box([p for s in shapes for p in s if p[0] > split]),
            [s for s in centre if (s[0][0] + s[-1][0]) / 2 < split],
            [s for s in centre if (s[0][0] + s[-1][0]) / 2 > split])


def _enters(segment, box) -> bool:
    # Every Center segment is horizontal or vertical, so it is its own bounding box.
    (x0, y0), (x1, y1) = segment[0], segment[-1]
    return (min(x0, x1) < box[2] and max(x0, x1) > box[0]
            and min(y0, y1) < box[3] and max(y0, y1) > box[1])


def test_every_manifest_drawing_is_checked():
    assert len(_base_drawings()) == len(list(OUT.glob("*.svg")))


@pytest.mark.parametrize("svg_name", _base_drawings())
def test_views_centre_line_tips_are_at_least_the_clearance_apart(svg_name):
    svg = (OUT / svg_name).read_text()
    _, _, head, side_axis = _two_views(svg)
    head_tip = max(x for s in head for x, _ in s)
    side_tip = min(x for s in side_axis for x, _ in s)

    white_dots = (side_tip - head_tip) * _printed_dots_per_mm(svg)

    assert white_dots >= VIEW_CLEARANCE_DOTS - _DOT_TOLERANCE


@pytest.mark.parametrize("svg_name", _base_drawings())
def test_no_centre_line_enters_the_other_view(svg_name):
    front, side, head, side_axis = _two_views((OUT / svg_name).read_text())

    assert [s for s in head if _enters(s, side)] == []
    assert [s for s in side_axis if _enters(s, front)] == []
