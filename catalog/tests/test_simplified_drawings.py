"""Guards on the committed drawings of the families drawn in simplified views."""
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from catalog.models._registry import SIMPLIFIED_VIEWS

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "catalog/out"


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


# Families whose every drive mark is a filled shape; a hexagon socket is an outline.
_FILLED_MARK_FAMILIES = ("slotted_screw",)


@pytest.mark.parametrize("family", _FILLED_MARK_FAMILIES)
def test_simplified_drawings_have_a_filled_drive_mark(family):
    def filled(group) -> bool:
        return (bool(_elements(group)) and group.get("fill") == "rgb(0,0,0)"
                and group.get("stroke") == "none")

    without_mark = [svg for svg in _base_drawings(family)
                    if not filled(_groups(svg).get("Solid"))]

    assert without_mark == []


@pytest.mark.parametrize("family", sorted(SIMPLIFIED_VIEWS))
def test_simplified_base_drawings_differ_from_each_other(family):
    seen = {}
    for svg in _base_drawings(family):
        groups = _groups(svg)
        content = (_elements(groups.get("Visible")), _elements(groups.get("Solid")))
        seen.setdefault(content, []).append(svg)

    assert [names for names in seen.values() if len(names) > 1] == []
