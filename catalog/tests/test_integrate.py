import json
import os
from pathlib import Path

import pytest

# A rewrite inside the same clock tick as the first copy would keep the mtime and go unseen.
LONG_AGO_NS = 1_000_000_000 * 10**9


def _write_manifest(tmp_path: Path, standards: dict) -> Path:
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"standards": standards}))
    return manifest


def _snapshot(directory: Path) -> dict:
    return {
        str(path.relative_to(directory)): path.read_bytes()
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    }


def test_integrate_copies_each_listed_drawing_once(tmp_path: Path):
    from catalog.integrate import apply

    out = tmp_path / "out"; out.mkdir()
    (out / "din125.svg").write_text("<svg/>")
    manifest = _write_manifest(tmp_path, {
        "din125": {"svg": "din125.svg"},
        "din125p": {"svg": "din125.svg", "alias_of": "din125"},
    })
    static_dir = tmp_path / "static"

    result = apply(str(manifest), str(out), str(static_dir))

    assert result == {"copied": ["din125.svg"], "removed": []}
    assert _snapshot(static_dir) == {"din125.svg": b"<svg/>"}


def test_integrate_reports_nothing_when_static_is_in_sync(tmp_path: Path):
    from catalog.integrate import apply

    out = tmp_path / "out"; out.mkdir()
    (out / "din125.svg").write_text("<svg/>")
    manifest = _write_manifest(tmp_path, {"din125": {"svg": "din125.svg"}})
    static_dir = tmp_path / "static"
    apply(str(manifest), str(out), str(static_dir))
    os.utime(static_dir / "din125.svg", ns=(LONG_AGO_NS, LONG_AGO_NS))

    result = apply(str(manifest), str(out), str(static_dir))

    assert result == {"copied": [], "removed": []}
    assert (static_dir / "din125.svg").stat().st_mtime_ns == LONG_AGO_NS


def test_integrate_rewrites_a_served_drawing_that_differs(tmp_path: Path):
    from catalog.integrate import apply

    out = tmp_path / "out"; out.mkdir()
    (out / "din125.svg").write_text("<svg>new</svg>")
    manifest = _write_manifest(tmp_path, {"din125": {"svg": "din125.svg"}})
    static_dir = tmp_path / "static"; static_dir.mkdir()
    (static_dir / "din125.svg").write_text("<svg>old</svg>")

    result = apply(str(manifest), str(out), str(static_dir))

    assert result == {"copied": ["din125.svg"], "removed": []}
    assert (static_dir / "din125.svg").read_text() == "<svg>new</svg>"


def test_integrate_removes_an_unlisted_svg_but_no_other_file(tmp_path: Path):
    from catalog.integrate import apply

    out = tmp_path / "out"; out.mkdir()
    (out / "din125.svg").write_text("<svg/>")
    manifest = _write_manifest(tmp_path, {"din125": {"svg": "din125.svg"}})
    static_dir = tmp_path / "static"; static_dir.mkdir()
    (static_dir / "stale.svg").write_text("<svg>stale</svg>")
    (static_dir / "din_125.png").write_bytes(b"\x89PNG")
    (static_dir / "nested").mkdir()
    (static_dir / "nested" / "kept.svg").write_text("<svg>kept</svg>")

    result = apply(str(manifest), str(out), str(static_dir))

    assert result == {"copied": ["din125.svg"], "removed": ["stale.svg"]}
    assert _snapshot(static_dir) == {
        "din125.svg": b"<svg/>",
        "din_125.png": b"\x89PNG",
        "nested/kept.svg": b"<svg>kept</svg>",
    }


def test_integrate_touches_nothing_when_a_source_svg_is_missing(tmp_path: Path):
    from catalog.integrate import apply

    out = tmp_path / "out"; out.mkdir()
    (out / "din125.svg").write_text("<svg>new</svg>")
    manifest = _write_manifest(tmp_path, {
        "din125": {"svg": "din125.svg"},
        "din999": {"svg": "din999.svg"},
    })
    static_dir = tmp_path / "static"; static_dir.mkdir()
    (static_dir / "din125.svg").write_text("<svg>old</svg>")
    (static_dir / "stale.svg").write_text("<svg>stale</svg>")
    before = _snapshot(static_dir)

    with pytest.raises(FileNotFoundError, match="din999"):
        apply(str(manifest), str(out), str(static_dir))

    assert _snapshot(static_dir) == before


def test_integrate_names_the_standard_whose_source_is_missing(tmp_path: Path):
    from catalog.integrate import apply

    out = tmp_path / "out"; out.mkdir()
    manifest = _write_manifest(tmp_path, {"m12-alias": {"svg": "din999.svg"}})

    with pytest.raises(FileNotFoundError, match="m12-alias"):
        apply(str(manifest), str(out), str(tmp_path / "static"))


def test_integrate_reports_sorted_file_names(tmp_path: Path):
    from catalog.integrate import apply

    out = tmp_path / "out"; out.mkdir()
    (out / "z.svg").write_text("<svg>z</svg>")
    (out / "a.svg").write_text("<svg>a</svg>")
    manifest = _write_manifest(tmp_path, {"a": {"svg": "z.svg"}, "b": {"svg": "a.svg"}})
    static_dir = tmp_path / "static"; static_dir.mkdir()
    for name in ("m.svg", "y.svg", "c.svg"):
        (static_dir / name).write_text("<svg>stale</svg>")

    result = apply(str(manifest), str(out), str(static_dir))

    assert result == {"copied": ["a.svg", "z.svg"], "removed": ["c.svg", "m.svg", "y.svg"]}


def test_integrate_refuses_a_manifest_without_drawings(tmp_path: Path):
    from catalog.integrate import apply

    out = tmp_path / "out"; out.mkdir()
    manifest = _write_manifest(tmp_path, {})
    static_dir = tmp_path / "static"; static_dir.mkdir()
    (static_dir / "din125.svg").write_text("<svg/>")
    before = _snapshot(tmp_path)

    with pytest.raises(ValueError, match="no drawings"):
        apply(str(manifest), str(out), str(static_dir))

    assert _snapshot(tmp_path) == before


@pytest.mark.parametrize(
    "name", ["../din1.svg", "sub/din1.svg", "din_1.png", "/abs/din1.svg", ".."]
)
def test_integrate_refuses_an_svg_name_that_is_not_a_bare_svg_file(tmp_path: Path, name: str):
    from catalog.integrate import apply

    out = tmp_path / "out"; (out / "sub").mkdir(parents=True)
    for source in (tmp_path / "din1.svg", out / "sub" / "din1.svg", out / "din_1.png"):
        source.write_text("<svg>new</svg>")
    (out / "din125.svg").write_text("<svg>new</svg>")
    manifest = _write_manifest(tmp_path, {
        "din125": {"svg": "din125.svg"},
        "m12-alias": {"svg": name},
    })
    static_dir = tmp_path / "static"; static_dir.mkdir()
    (static_dir / "din125.svg").write_text("<svg>old</svg>")
    (static_dir / "din_1.png").write_bytes(b"\x89PNG")
    (static_dir / "stale.svg").write_text("<svg>stale</svg>")
    before = _snapshot(tmp_path)

    with pytest.raises(ValueError, match="m12-alias"):
        apply(str(manifest), str(out), str(static_dir))

    assert _snapshot(tmp_path) == before


def test_served_svgs_match_the_manifest():
    import hashlib

    root = Path(__file__).resolve().parents[2]
    standards = json.loads((root / "catalog/out/manifest.json").read_text())["standards"]
    served = root / "static/images/standards"

    stale = []
    for key, entry in sorted(standards.items()):
        path = served / entry["svg"]
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            stale.append(key)

    assert stale == []
