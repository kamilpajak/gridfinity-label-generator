import json
import re
from pathlib import Path

from catalog.schema import validate_entry
from catalog.models._registry import build_part

DATA = Path("catalog/dimensions/slotted_screws.json")
_FORBIDDEN = ("reyher", "stalmut")
# ISO aliases -> DIN slotted bases; DIN aliases -> ISO cross bases.
_ALIASES = {
    "iso1207": "din84", "iso1580": "din85", "iso2009": "din963", "iso2010": "din964",
    "din7985": "iso7045", "din965": "iso7046", "din966": "iso7047",
}
_BASES = {"din84", "din85", "din963", "din964", "iso7045", "iso7046", "iso7047"}
_HEADS = ("cheese", "pan", "countersunk", "raised")
_DRIVES = ("slot", "cross")
_BASE_HEAD_DRIVE = {
    "din84": ("cheese", "slot"), "din85": ("pan", "slot"),
    "din963": ("countersunk", "slot"), "din964": ("raised", "slot"),
    "iso7045": ("pan", "cross"), "iso7046": ("countersunk", "cross"),
    "iso7047": ("raised", "cross"),
}
_DIN964_M10_SLOT_DEPTH_MM = (4.0, 4.6)       # tabulated t min / max, from the lens apex
# ISO 7047:2011 Table 1 at M10. DIN 966 tabulates dk 18.0, f 2.5 and m 10.0 for the same screw.
_ISO7047_M10_HEAD_MM = {"dk": 18.3, "raised_f": 2.3, "drive_m": 10.4}
_ISO7047_M10_PENETRATION_MM = (5.5, 6.0)     # type H min / max (Table 1), ISO 4757 2.2 datum
_ISO7046_M10_DRIVE_M_MM = 10.0               # type H m ref, ISO 7046-1:2011 Table 1
# The radius each pan base carries: ISO 1580 rounds the top corner, ISO 7045 domes the top.
_PAN_RADIUS_FIELD = {"din85": "pan_corner_r", "iso7045": "pan_dome_r"}
_PAN_M10_RADIUS_MM = {"din85": 3.0, "iso7045": 16.0}     # tabulated rf (ISO 1580, ISO 7045)


def test_every_slotted_screw_entry_validates_and_builds():
    entries = json.loads(DATA.read_text())
    assert len(entries) == 14                                     # 7 bases + 7 aliases
    problems = []
    for sid, entry in entries.items():
        problems += validate_entry(sid, entry)
        if "alias_of" in entry:
            continue
        build_part(entry["family"], entry["shape"])
    assert problems == []


def test_bases_and_family_head_drive():
    entries = json.loads(DATA.read_text())
    bases = {sid for sid, e in entries.items() if "alias_of" not in e}
    assert bases == _BASES
    for sid in bases:
        entry = entries[sid]
        assert entry["family"] == "slotted_screw", f"{sid}: unexpected family {entry['family']}"
        assert entry["hardwareType"] == "screw"
        assert entry["shape"]["head"] in _HEADS
        assert entry["shape"]["drive"] in _DRIVES
        head, drive = _BASE_HEAD_DRIVE[sid]
        assert entry["shape"]["head"] == head, f"{sid}: expected head {head!r}"
        assert entry["shape"]["drive"] == drive, f"{sid}: expected drive {drive!r}"


def test_aliases_point_at_their_bases():
    entries = json.loads(DATA.read_text())
    for alias_id, base_id in _ALIASES.items():
        assert base_id in entries and "family" in entries[base_id], f"{base_id} base missing"
        assert entries[alias_id]["alias_of"] == base_id, f"{alias_id} must alias {base_id}"
        assert "alias_of" not in entries[base_id], f"{base_id} must be a base, not an alias"


def test_din966_is_the_cross_recessed_screw():
    entries = json.loads(DATA.read_text())
    base = entries[entries["din966"]["alias_of"]]
    assert base["shape"]["drive"] == "cross"


def test_din964_slot_depth_is_inside_the_tabulated_range():
    shape = json.loads(DATA.read_text())["din964"]["shape"]
    t_min, t_max = _DIN964_M10_SLOT_DEPTH_MM
    assert t_min <= shape["drive_t"] <= t_max


def test_iso7047_head_carries_the_iso_values():
    shape = json.loads(DATA.read_text())["iso7047"]["shape"]
    assert {field: shape[field] for field in _ISO7047_M10_HEAD_MM} == _ISO7047_M10_HEAD_MM


def test_iso7047_recess_depth_is_inside_the_tabulated_penetration():
    shape = json.loads(DATA.read_text())["iso7047"]["shape"]
    t_min, t_max = _ISO7047_M10_PENETRATION_MM
    assert t_min <= shape["drive_t"] <= t_max


def test_iso7046_recess_diameter_is_the_tabulated_value():
    shape = json.loads(DATA.read_text())["iso7046"]["shape"]
    assert shape["drive_m"] == _ISO7046_M10_DRIVE_M_MM


def test_pan_bases_carry_the_radius_of_their_own_profile():
    entries = json.loads(DATA.read_text())
    for sid, field in _PAN_RADIUS_FIELD.items():
        given = {f for f in _PAN_RADIUS_FIELD.values() if f in entries[sid]["shape"]}
        assert given == {field}, f"{sid}: expected only {field}, got {sorted(given)}"


def test_pan_bases_carry_the_tabulated_radius():
    entries = json.loads(DATA.read_text())
    for sid, field in _PAN_RADIUS_FIELD.items():
        assert entries[sid]["shape"][field] == _PAN_M10_RADIUS_MM[sid], f"{sid}: {field}"


def test_pan_heads_keep_the_tabulated_dk_and_k():
    entries = json.loads(DATA.read_text())
    for sid in _PAN_RADIUS_FIELD:
        shape = entries[sid]["shape"]
        bb = build_part("slotted_screw", {**shape, "cut_drive": False}).bounding_box()
        assert round(bb.size.X, 1) == shape["dk"], f"{sid}: head diameter"
        assert round(bb.max.Z, 1) == shape["k"], f"{sid}: head height"


def test_pan_recess_removes_head_material():
    entries = json.loads(DATA.read_text())
    for sid in _PAN_RADIUS_FIELD:
        shape = entries[sid]["shape"]
        cut = build_part("slotted_screw", shape)
        uncut = build_part("slotted_screw", {**shape, "cut_drive": False})
        assert cut.volume < uncut.volume, f"{sid}: the recess cut nothing"


def test_slotted_pan_source_calls_the_wall_taper_representative():
    source = json.loads(DATA.read_text())["din85"]["source"].lower()
    assert re.search(r"taper[^.]*representative", source)


def test_every_entry_is_sourced_and_verified():
    entries = json.loads(DATA.read_text())
    for sid, entry in entries.items():
        assert len(entry["source"]) >= 3, f"{sid}: missing source"
        assert entry.get("verified") is True, f"{sid}: must be verified against >=2 tables"


def test_sources_state_m10_and_name_no_private_catalogue():
    entries = json.loads(DATA.read_text())
    for sid, entry in entries.items():
        low = entry["source"].lower()
        assert "m10" in low, f"{sid}: source must state the M10 representative size"
        for tok in _FORBIDDEN:
            assert tok not in low, f"{sid}: source names forbidden token '{tok}'"
