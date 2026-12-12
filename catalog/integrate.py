"""Sync the served drawings in static/ with the SVGs the manifest lists."""
import json
from pathlib import Path

MANIFEST_PATH = "catalog/out/manifest.json"
OUT_DIR = "catalog/out"
STATIC_DIR = "static/images/standards"


def apply(manifest_path, out_dir, static_dir) -> dict:
    """Make static_dir hold exactly the manifest's SVGs, or change nothing.

    Every source is read before the first write, so a missing one leaves static_dir as it was.
    """
    standards = json.loads(Path(manifest_path).read_text())["standards"]

    sources = {}
    for sid, meta in sorted(standards.items()):
        name = meta["svg"]
        if name in sources:
            continue
        src = Path(out_dir) / name
        if not src.is_file():
            raise FileNotFoundError(f"generated SVG missing for {sid}: {src}")
        sources[name] = src.read_bytes()

    static = Path(static_dir)
    static.mkdir(parents=True, exist_ok=True)
    copied = []
    for name, content in sorted(sources.items()):
        target = static / name
        if not target.is_file() or target.read_bytes() != content:
            target.write_bytes(content)
            copied.append(name)

    removed = sorted(
        path.name
        for path in static.glob("*.svg")
        if path.is_file() and path.name not in sources
    )
    for name in removed:
        (static / name).unlink()

    return {"copied": copied, "removed": removed}


if __name__ == "__main__":
    result = apply(MANIFEST_PATH, OUT_DIR, STATIC_DIR)
    print(f"copied {len(result['copied'])}, removed {len(result['removed'])}")
