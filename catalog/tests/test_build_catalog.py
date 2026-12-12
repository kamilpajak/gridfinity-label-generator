import json
from pathlib import Path


def test_build_generates_svg_and_manifest_for_valid_entries(tmp_path: Path):
    from catalog.build_catalog import build

    dims = tmp_path / "dimensions"
    dims.mkdir()
    (dims / "washers.json").write_text(json.dumps({
        "din125": {
            "family": "flat_washer",
            "shape": {"d_inner": 13.0, "d_outer": 24.0, "thickness": 2.5},
            "hardwareType": "washer",
            "source": "DIN 125-1:2011 (M12)",
            "verified": False,
            "designations": [{"system": "DIN", "code": "125"}],
        }
    }))
    out = tmp_path / "out"
    manifest = tmp_path / "manifest.json"

    report = build(str(dims), str(out), str(manifest))

    assert report["ok"] == ["din125"]
    assert (out / "din125.svg").exists()
    m = json.loads(manifest.read_text())
    assert m["standards"]["din125"]["svg"] == "din125.svg"
    assert len(m["standards"]["din125"]["sha256"]) == 64
    assert "build123d" in m["toolchain"]


def test_toolchain_records_real_ocp_version(tmp_path: Path):
    from catalog.build_catalog import build

    dims = tmp_path / "dimensions"
    dims.mkdir()
    (dims / "washers.json").write_text(json.dumps({
        "din125": {
            "family": "flat_washer",
            "shape": {"d_inner": 13.0, "d_outer": 24.0, "thickness": 2.5},
            "hardwareType": "washer",
            "source": "DIN 125-1:2011 (M12)",
            "verified": False,
            "designations": [{"system": "DIN", "code": "125"}],
        }
    }))
    out = tmp_path / "out"
    manifest_path = tmp_path / "manifest.json"

    build(str(dims), str(out), str(manifest_path))

    manifest = json.loads(manifest_path.read_text())
    toolchain = manifest["toolchain"]
    assert "unknown" not in toolchain.values(), (
        f"manifest toolchain has 'unknown' values: {toolchain}"
    )
    assert "cadquery-ocp-novtk" in toolchain, (
        f"cadquery-ocp-novtk not in toolchain keys: {list(toolchain.keys())}"
    )
    assert isinstance(toolchain["cadquery-ocp-novtk"], str)
    assert toolchain["cadquery-ocp-novtk"] != ""


def test_build_reports_failed_entry_without_aborting(tmp_path: Path):
    from catalog.build_catalog import build

    dims = tmp_path / "dimensions"
    dims.mkdir()
    (dims / "washers.json").write_text(json.dumps({
        "bad1": {
            "family": "flat_washer",
            "shape": {"d_inner": 30.0, "d_outer": 10.0, "thickness": 2.0},
            "hardwareType": "washer",
            "source": "x",
            "designations": [{"system": "DIN", "code": "1"}],
        },
        "din125": {
            "family": "flat_washer",
            "shape": {"d_inner": 13.0, "d_outer": 24.0, "thickness": 2.5},
            "hardwareType": "washer",
            "source": "DIN 125-1:2011",
            "designations": [{"system": "DIN", "code": "125"}],
        },
    }))
    report = build(str(dims), str(tmp_path / "out"), str(tmp_path / "manifest.json"))
    assert "din125" in report["ok"]
    assert any(f["id"] == "bad1" for f in report["failed"])


def test_alias_points_at_base_svg_without_a_new_file(tmp_path: Path):
    from catalog.build_catalog import build

    dims = tmp_path / "dimensions"
    dims.mkdir()
    (dims / "washers.json").write_text(json.dumps({
        "din125": {
            "family": "flat_washer",
            "shape": {"d_inner": 13.0, "d_outer": 24.0, "thickness": 2.5},
            "hardwareType": "washer",
            "source": "DIN 125-1:2011 (M12)",
            "designations": [{"system": "DIN", "code": "125"}],
        },
        "din125p": {
            "alias_of": "din125",
            "hardwareType": "washer",
            "source": "DIN 125 P (plated variant of DIN 125; identical geometry)",
            "designations": [{"system": "DIN", "code": "125 P"}],
        },
    }))
    out = tmp_path / "out"
    manifest = tmp_path / "manifest.json"

    report = build(str(dims), str(out), str(manifest))

    assert "din125p" in report["ok"]
    m = json.loads(manifest.read_text())["standards"]
    # the alias points at the base's rendered file and hash, and records the link
    assert m["din125p"]["svg"] == "din125.svg"
    assert m["din125p"]["sha256"] == m["din125"]["sha256"]
    assert m["din125p"]["alias_of"] == "din125"
    # no duplicate SVG file is written for the alias
    assert not (out / "din125p.svg").exists()


def test_manifest_marks_an_unthreaded_entry_ready(tmp_path: Path):
    from catalog.build_catalog import build

    dims = tmp_path / "dimensions"
    dims.mkdir()
    (dims / "washers.json").write_text(json.dumps({
        "din125": {
            "family": "flat_washer",
            "shape": {"d_inner": 13.0, "d_outer": 24.0, "thickness": 2.5},
            "hardwareType": "washer",
            "source": "DIN 125-1:2011 (M12)",
            "designations": [{"system": "DIN", "code": "125"}],
        }
    }))
    manifest = tmp_path / "manifest.json"

    build(str(dims), str(tmp_path / "out"), str(manifest))

    assert json.loads(manifest.read_text())["standards"]["din125"]["ready"] is True


def test_manifest_marks_a_threaded_entry_not_ready(tmp_path: Path):
    from catalog.build_catalog import build

    dims = tmp_path / "dimensions"
    dims.mkdir()
    (dims / "nuts.json").write_text(json.dumps({
        "iso4032": {
            "family": "hex_nut",
            "shape": {"s": 18.0, "m": 10.8, "bore": 10.2},
            "hardwareType": "nut",
            "source": "ISO 4032 (M12) — fixture",
            "designations": [{"system": "ISO", "code": "4032"}],
        }
    }))
    manifest = tmp_path / "manifest.json"

    build(str(dims), str(tmp_path / "out"), str(manifest))

    assert json.loads(manifest.read_text())["standards"]["iso4032"]["ready"] is False


def test_alias_takes_its_readiness_from_the_base(tmp_path: Path):
    from catalog.build_catalog import build

    dims = tmp_path / "dimensions"
    dims.mkdir()
    (dims / "washers.json").write_text(json.dumps({
        "din125": {
            "family": "flat_washer",
            "shape": {"d_inner": 13.0, "d_outer": 24.0, "thickness": 2.5},
            "hardwareType": "washer",
            "source": "DIN 125-1:2011 (M12)",
            "designations": [{"system": "DIN", "code": "125"}],
        },
        "din125p": {
            "alias_of": "din125",
            "hardwareType": "washer",
            "source": "DIN 125 P (plated variant of DIN 125; identical geometry)",
            "designations": [{"system": "DIN", "code": "125 P"}],
        },
    }))
    manifest = tmp_path / "manifest.json"

    build(str(dims), str(tmp_path / "out"), str(manifest))

    assert json.loads(manifest.read_text())["standards"]["din125p"]["ready"] is True


def test_alias_of_a_threaded_base_is_not_ready(tmp_path: Path):
    from catalog.build_catalog import build

    dims = tmp_path / "dimensions"
    dims.mkdir()
    (dims / "nuts.json").write_text(json.dumps({
        "iso4032": {
            "family": "hex_nut",
            "shape": {"s": 18.0, "m": 10.8, "bore": 10.2},
            "hardwareType": "nut",
            "source": "ISO 4032 (M12) — fixture",
            "designations": [{"system": "ISO", "code": "4032"}],
        },
        "iso8673": {
            "alias_of": "iso4032",
            "hardwareType": "nut",
            "source": "ISO 8673 (fine-pitch variant of ISO 4032; identical geometry)",
            "designations": [{"system": "ISO", "code": "8673"}],
        },
    }))
    manifest = tmp_path / "manifest.json"

    build(str(dims), str(tmp_path / "out"), str(manifest))

    assert json.loads(manifest.read_text())["standards"]["iso8673"]["ready"] is False


def test_manifest_is_written_in_the_committed_format(tmp_path: Path):
    from catalog.build_catalog import build

    dims = tmp_path / "dimensions"
    dims.mkdir()
    (dims / "washers.json").write_text(json.dumps({
        "din125": {
            "family": "flat_washer",
            "shape": {"d_inner": 13.0, "d_outer": 24.0, "thickness": 2.5},
            "hardwareType": "washer",
            "source": "DIN 125-1:2011 (M12)",
            "designations": [{"system": "DIN", "code": "125"}],
        }
    }))
    manifest = tmp_path / "manifest.json"

    build(str(dims), str(tmp_path / "out"), str(manifest))

    text = manifest.read_text()
    assert text.startswith('{\n\t"standards": {\n\t\t"din125": {\n')
    assert text.endswith("\n}\n")


def test_ready_threaded_family_marks_its_base_and_alias_ready(tmp_path: Path, monkeypatch):
    from catalog.build_catalog import build
    from catalog.models import _registry

    monkeypatch.setattr(_registry, "READY_THREADED_FAMILIES", frozenset({"hex_nut"}))
    dims = tmp_path / "dimensions"
    dims.mkdir()
    (dims / "nuts.json").write_text(json.dumps({
        "iso4032": {
            "family": "hex_nut",
            "shape": {"s": 18.0, "m": 10.8, "bore": 10.2},
            "hardwareType": "nut",
            "source": "ISO 4032 (M12) — fixture",
            "designations": [{"system": "ISO", "code": "4032"}],
        },
        "iso8673": {
            "alias_of": "iso4032",
            "hardwareType": "nut",
            "source": "ISO 8673 (fine-pitch variant of ISO 4032; identical geometry)",
            "designations": [{"system": "ISO", "code": "8673"}],
        },
    }))
    manifest = tmp_path / "manifest.json"

    build(str(dims), str(tmp_path / "out"), str(manifest))

    standards = json.loads(manifest.read_text())["standards"]
    assert standards["iso4032"]["ready"] is True
    assert standards["iso8673"]["ready"] is True


def test_unclassified_family_fails_and_leaves_no_drawing(tmp_path: Path, monkeypatch):
    from catalog.build_catalog import build
    from catalog.models import _registry

    monkeypatch.setitem(_registry.KNOWN_FAMILIES, "plain_disc", _registry.KNOWN_FAMILIES["flat_washer"])
    dims = tmp_path / "dimensions"
    dims.mkdir()
    (dims / "washers.json").write_text(json.dumps({
        "din9999": {
            "family": "plain_disc",
            "shape": {"d_inner": 13.0, "d_outer": 24.0, "thickness": 2.5},
            "hardwareType": "washer",
            "source": "fixture",
            "designations": [{"system": "DIN", "code": "9999"}],
        }
    }))
    out = tmp_path / "out"
    manifest = tmp_path / "manifest.json"

    report = build(str(dims), str(out), str(manifest))

    assert [failure["id"] for failure in report["failed"]] == ["din9999"]
    assert "plain_disc" in report["failed"][0]["reason"]
    assert json.loads(manifest.read_text())["standards"] == {}
    assert not (out / "din9999.svg").exists()


def test_alias_to_missing_base_is_reported(tmp_path: Path):
    from catalog.build_catalog import build

    dims = tmp_path / "dimensions"
    dims.mkdir()
    (dims / "washers.json").write_text(json.dumps({
        "din125p": {
            "alias_of": "din125",
            "hardwareType": "washer",
            "source": "alias whose base is absent",
            "designations": [{"system": "DIN", "code": "125 P"}],
        },
    }))
    report = build(str(dims), str(tmp_path / "out"), str(tmp_path / "manifest.json"))
    assert any(f["id"] == "din125p" for f in report["failed"])


def test_build_renders_a_hex_nut_entry(tmp_path: Path):
    from catalog.build_catalog import build

    dims = tmp_path / "dimensions"
    dims.mkdir()
    (dims / "nuts.json").write_text(json.dumps({
        "iso4032": {
            "family": "hex_nut",
            "shape": {"s": 18.0, "m": 10.8, "bore": 10.2},
            "hardwareType": "nut",
            "source": "ISO 4032 (M12) — fixture",
            "verified": False,
            "designations": [{"system": "ISO", "code": "4032"}],
        }
    }))
    out = tmp_path / "out"
    manifest = tmp_path / "manifest.json"

    report = build(str(dims), str(out), str(manifest))

    assert report["ok"] == ["iso4032"]
    assert (out / "iso4032.svg").exists()
    m = json.loads(manifest.read_text())["standards"]
    assert m["iso4032"]["svg"] == "iso4032.svg"
    assert m["iso4032"]["family"] == "hex_nut"
    assert len(m["iso4032"]["sha256"]) == 64


def test_build_draws_the_drive_symbol_for_a_slotted_screw(tmp_path: Path):
    import math
    import re
    import xml.etree.ElementTree as ET
    from catalog.build_catalog import build

    shape = {"head": "pan", "drive": "slot", "dk": 20.0, "k": 6.0, "length": 30.0,
             "d_shank": 10.0, "drive_w": 2.5, "drive_t": 2.6}
    dims = tmp_path / "dimensions"
    dims.mkdir()
    (dims / "slotted_screws.json").write_text(json.dumps({
        "din85": {
            "family": "slotted_screw",
            "shape": shape,
            "hardwareType": "screw",
            "source": "DIN 85 (M10) — fixture",
            "verified": False,
            "designations": [{"system": "DIN", "code": "85"}],
        }
    }))
    out = tmp_path / "out"

    report = build(str(dims), str(out), str(tmp_path / "manifest.json"))

    assert report["ok"] == ["din85"]
    root = ET.fromstring((out / "din85.svg").read_text())
    visible = next(g for g in root.iter() if g.get("id") == "Visible")
    r = shape["dk"] / 2 / math.sqrt(2)
    num = r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?"
    ends = []
    for el in visible:
        if el.tag.rsplit("}", 1)[-1] == "line":
            ends.append([(float(el.get("x1")), float(el.get("y1"))),
                         (float(el.get("x2")), float(el.get("y2")))])
        elif el.tag.rsplit("}", 1)[-1] == "path":
            for sub in re.split(r"(?=M)", el.get("d")):
                pts = [(float(x), float(y)) for x, y in re.findall(rf"({num})[ ,]+({num})", sub)]
                if pts:
                    ends.append(pts)

    def is_slot(pts):
        return (len(pts) == 2
                and math.dist(pts[0], (-r, -r)) < 1e-3 and math.dist(pts[1], (r, r)) < 1e-3)

    assert sum(is_slot(p) for p in ends) == 1


def test_build_draws_the_uncut_countersunk_rim_in_the_axial_view(tmp_path: Path):
    import math
    import re
    import xml.etree.ElementTree as ET
    from catalog.build_catalog import build

    shape = {"head": "countersunk", "drive": "slot", "dk": 18.0, "k": 5.0, "length": 30.0,
             "d_shank": 10.0, "drive_w": 2.5, "drive_t": 2.3}
    dims = tmp_path / "dimensions"
    dims.mkdir()
    (dims / "slotted_screws.json").write_text(json.dumps({
        "din963": {
            "family": "slotted_screw",
            "shape": shape,
            "hardwareType": "screw",
            "source": "DIN 963 (M10) — fixture",
            "verified": False,
            "designations": [{"system": "DIN", "code": "963"}],
        }
    }))
    out = tmp_path / "out"

    report = build(str(dims), str(out), str(tmp_path / "manifest.json"))

    assert report["ok"] == ["din963"]
    root = ET.fromstring((out / "din963.svg").read_text())
    visible = next(g for g in root.iter() if g.get("id") == "Visible")
    num = r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?"
    paths = []
    for el in visible:
        if el.tag.rsplit("}", 1)[-1] == "path":
            for sub in re.split(r"(?=M)", el.get("d")):
                pts = [(float(x), float(y)) for x, y in re.findall(rf"({num})[ ,]+({num})", sub)]
                if pts:
                    paths.append(pts)

    def is_rim(pts):
        return (math.dist(pts[0], pts[-1]) < 1e-3
                and all(abs(math.hypot(x, y) - shape["dk"] / 2) < 0.01 for x, y in pts))

    assert sum(is_rim(p) for p in paths) == 1


def test_build_output_unchanged_for_family_without_axial_view(tmp_path: Path):
    from catalog.build_catalog import build
    from catalog.models._registry import build_part
    from catalog.render import render_two_views, preset_for_hardware_type

    shape = {"s": 18.0, "m": 10.8, "bore": 10.2}
    dims = tmp_path / "dimensions"
    dims.mkdir()
    (dims / "nuts.json").write_text(json.dumps({
        "iso4032": {
            "family": "hex_nut",
            "shape": shape,
            "hardwareType": "nut",
            "source": "ISO 4032 (M12) — fixture",
            "verified": False,
            "designations": [{"system": "ISO", "code": "4032"}],
        }
    }))
    out = tmp_path / "out"
    build(str(dims), str(out), str(tmp_path / "manifest.json"))

    direct = tmp_path / "direct.svg"
    render_two_views(build_part("hex_nut", shape), preset_for_hardware_type("nut"), str(direct))

    assert (out / "iso4032.svg").read_bytes() == direct.read_bytes()


def test_build_leaves_no_hidden_edge_in_the_slotted_screw_axial_view(tmp_path: Path):
    import re
    import xml.etree.ElementTree as ET
    from catalog.build_catalog import build

    shape = {"head": "pan", "drive": "slot", "dk": 20.0, "k": 6.0, "length": 30.0,
             "d_shank": 10.0, "drive_w": 2.5, "drive_t": 2.6}
    dims = tmp_path / "dimensions"
    dims.mkdir()
    (dims / "slotted_screws.json").write_text(json.dumps({
        "din85": {
            "family": "slotted_screw",
            "shape": shape,
            "hardwareType": "screw",
            "source": "DIN 85 (M10) — fixture",
            "verified": False,
            "designations": [{"system": "DIN", "code": "85"}],
        }
    }))
    out = tmp_path / "out"

    report = build(str(dims), str(out), str(tmp_path / "manifest.json"))

    assert report["ok"] == ["din85"]
    root = ET.fromstring((out / "din85.svg").read_text())
    hidden = next(g for g in root.iter() if g.get("id") == "Hidden")
    num = r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?"
    xs_per_shape = [
        [float(x) for x, _ in re.findall(rf"({num})[ ,]+({num})", el.get("d") or "")]
        or [float(el.get("x1")), float(el.get("x2"))]
        for el in hidden
    ]
    front_edge = shape["dk"] / 2 + 0.01
    assert not [xs for xs in xs_per_shape if all(x <= front_edge for x in xs)]
