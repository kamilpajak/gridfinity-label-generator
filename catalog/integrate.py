"""Sync the served drawings in static/ with the SVGs the manifest lists."""
import json
from pathlib import Path

MANIFEST_PATH = "catalog/out/manifest.json"
OUT_DIR = "catalog/out"
STATIC_DIR = "static/images/standards"


def apply(manifest_path, out_dir, static_dir) -> dict:
    """Make static_dir hold exactly the manifest's SVGs.

    Every entry is checked and every source read before the first change, so an empty
    manifest, a bad file name or a missing source leaves static_dir as it was.
    """
    standards = json.loads(Path(manifest_path).read_text())["standards"]
    if not standards:
        raise ValueError(f"manifest lists no drawings: {manifest_path}")

    sources = {}
    for sid, meta in sorted(standards.items()):
        name = meta["svg"]
        if name in sources:
            continue
        if Path(name).name != name or Path(name).suffix != ".svg":
            raise ValueError(f"svg of {sid} is not a bare .svg file name: {name!r}")
        src = Path(out_dir) / name
        if not src.is_file():
            raise FileNotFoundError(f"generated SVG missing for {sid}: {src}")
        sources[name] = src.read_bytes()

    static = Path(static_dir)
    static.mkdir(parents=True, exist_ok=True)

    # Removal runs first: on a case-insensitive mount (macOS, Docker Desktop bind mount) a
    # served DIN125.svg passes as the listed din125.svg, and removing it last deleted the file.
    removed = sorted(
        path.name
        for path in static.glob("*.svg")
        if path.is_file() and path.name not in sources
    )
    for name in removed:
        (static / name).unlink()

    copied = []
    for name, content in sorted(sources.items()):
        target = static / name
        if not target.is_file() or target.read_bytes() != content:
            target.write_bytes(content)
            copied.append(name)

    return {"copied": copied, "removed": removed}


if __name__ == "__main__":
    result = apply(MANIFEST_PATH, OUT_DIR, STATIC_DIR)
    print(f"copied {len(result['copied'])}, removed {len(result['removed'])}")
    for removed_name in result["removed"]:
        print(f"removed {removed_name}")
