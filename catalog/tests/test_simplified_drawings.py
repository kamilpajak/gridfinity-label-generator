"""Guards on the committed drawings of the families drawn in simplified views."""
import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from catalog.build_catalog import _load_dimensions
from catalog.models._registry import SIMPLIFIED_VIEWS

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "catalog/out"
_SHAPES = {sid: entry["shape"] for sid, entry in
           _load_dimensions(str(ROOT / "catalog/dimensions")).items() if "shape" in entry}
_NUM = r"-?\d+(?:\.\d+)?"


def _base_drawings(family: str) -> list[str]:
    standards = json.loads((OUT / "manifest.json").read_text())["standards"]
    return sorted(entry["svg"] for entry in standards.values()
                  if entry["family"] == family and "alias_of" not in entry)


def _groups(svg_name: str) -> dict:
    root = ET.fromstring((OUT / svg_name).read_text())
    return {g.get("id"): g for g in root.iter() if g.get("id")}


def _elements(group) -> tuple:
    if group is None:
        return ()
    return tuple(sorted((el.tag.rsplit("}", 1)[-1], tuple(sorted(el.attrib.items())))
                        for el in group))


@pytest.mark.parametrize("family", sorted(SIMPLIFIED_VIEWS))
def test_simplified_family_has_committed_base_drawings(family):
    assert _base_drawings(family)


@pytest.mark.parametrize("family", sorted(SIMPLIFIED_VIEWS))
def test_simplified_drawings_have_no_hidden_lines(family):
    with_hidden = [svg for svg in _base_drawings(family) if "Hidden" in _groups(svg)]

    assert with_hidden == []


# The head-view mark each drive asks for; set and shoulder screws have no `drive` key and
# always carry a hexagon socket.
_DRIVE_MARKS = {"slot": "slot", "cross": "cross", "hex": "hex_socket", "lobular": "hexalobular"}
_FAMILY_MARKS = {"set_screw": "hex_socket", "shoulder_screw": "hex_socket"}
_TOLERANCE = 0.01


def _expected_mark(family: str, shape: dict) -> tuple[str, float]:
    """The mark kind and the head diameter it sits in, read from the dimension data."""
    kind = _FAMILY_MARKS.get(family) or _DRIVE_MARKS[shape["drive"]]
    return kind, shape["d"] if family == "set_screw" else shape["dk"]


def _closed_paths(group) -> list[list[tuple[float, float]]]:
    paths = []
    for el in group:
        if el.tag.rsplit("}", 1)[-1] != "path":
            continue
        points = [tuple(float(v) for v in pair.split(","))
                  for pair in re.findall(rf"{_NUM},{_NUM}", el.get("d"))]
        if len(points) > 3 and math.dist(points[0], points[-1]) < _TOLERANCE:
            paths.append(points[:-1])
    return paths


def _ring(points) -> tuple[tuple[float, float], float] | None:
    """Centre and radius when every point lies on one circle about the bounding-box centre."""
    xs, ys = [x for x, _ in points], [y for _, y in points]
    centre = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
    radii = [math.dist(centre, p) for p in points]
    return (centre, radii[0]) if max(radii) - min(radii) < _TOLERANCE else None


def _has_hexagon_mark(groups: dict, head_d: float) -> bool:
    rings = [(len(points), _ring(points)) for points in _closed_paths(groups["Visible"])]
    heads = [ring[0] for n, ring in rings if ring and abs(2 * ring[1] - head_d) < _TOLERANCE]
    hexagons = [ring[0] for n, ring in rings if ring and n == 6]
    return "Solid" not in groups and any(
        math.dist(hexagon, head) < _TOLERANCE for hexagon in hexagons for head in heads)


def _has_filled_mark(groups: dict) -> bool:
    solid = groups.get("Solid")
    return (solid is not None and bool(_elements(solid)) and solid.get("fill") == "rgb(0,0,0)"
            and solid.get("stroke") == "none")


@pytest.mark.parametrize("family", sorted(SIMPLIFIED_VIEWS))
def test_simplified_drawings_carry_the_drive_mark_their_data_asks_for(family):
    def carries(svg: str, shape: dict) -> bool:
        kind, head_d = _expected_mark(family, shape)
        groups = _groups(svg)
        if kind == "hex_socket":
            return _has_hexagon_mark(groups, head_d)
        return _has_filled_mark(groups)

    wrong = [svg for svg in _base_drawings(family) if not carries(svg, _SHAPES[svg[:-4]])]

    assert wrong == []


@pytest.mark.parametrize("family", sorted(SIMPLIFIED_VIEWS))
def test_simplified_base_drawings_differ_from_each_other(family):
    seen = {}
    for svg in _base_drawings(family):
        groups = _groups(svg)
        content = (_elements(groups.get("Visible")), _elements(groups.get("Solid")))
        seen.setdefault(content, []).append(svg)

    assert [names for names in seen.values() if len(names) > 1] == []
