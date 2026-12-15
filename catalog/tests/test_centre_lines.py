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
# A stub starts on the outline; both are stored to 3 decimals.
_COORD_TOLERANCE = 0.001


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

    Every chain begins inside its view's outline and its outermost long dash crosses it, so a
    segment belongs to each view whose box it touches; one that touches both is in both lists.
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
    front = _box([p for s in shapes for p in s if p[0] < split])
    side = _box([p for s in shapes for p in s if p[0] > split])
    centre = _polylines(layers["Center"])
    floating = [s for s in centre if not (_touches(s, front) or _touches(s, side))]
    assert floating == [], f"Center segments touching neither view: {floating}"
    return (front, side, [s for s in centre if _touches(s, front)],
            [s for s in centre if _touches(s, side)])


def _touches(segment, box) -> bool:
    (x0, y0), (x1, y1) = segment[0], segment[-1]
    return (min(x0, x1) <= box[2] + _COORD_TOLERANCE and max(x0, x1) >= box[0] - _COORD_TOLERANCE
            and min(y0, y1) <= box[3] + _COORD_TOLERANCE
            and max(y0, y1) >= box[1] - _COORD_TOLERANCE)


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


def _entering_the_other_view(svg_text: str) -> list:
    front, side, head, side_axis = _two_views(svg_text)
    return [s for s in head if _enters(s, side)] + [s for s in side_axis if _enters(s, front)]


def _head_stub_reaching_into_the_side_view(svg_text: str) -> str:
    """The drawing with the head view's right-hand stub run 1 mm into the side view's box."""
    front, side, _, _ = _two_views(svg_text)
    root = ET.fromstring(svg_text)
    for line in _layers(root)["Center"]:
        if float(line.get("x1")) == front[2] and float(line.get("y1")) == float(line.get("y2")):
            line.set("x2", str(side[0] + 1.0))
            return ET.tostring(root, encoding="unicode")
    raise AssertionError("no head-view stub starts on the right of the head outline")


@pytest.mark.parametrize("svg_name", _base_drawings())
def test_no_centre_line_enters_the_other_view(svg_name):
    assert _entering_the_other_view((OUT / svg_name).read_text()) == []


def test_guard_sees_a_head_stub_reaching_into_the_side_view():
    reaching = _head_stub_reaching_into_the_side_view((OUT / "din84.svg").read_text())

    assert _entering_the_other_view(reaching) != []
