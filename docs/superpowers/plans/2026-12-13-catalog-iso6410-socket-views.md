# Catalog: Simplified Views for Socket, Set and Shoulder Screws (ISO Batch A2) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Draw the 12 base drawings of `socket_screw` (7), `set_screw` (4) and `shoulder_screw` (1) in both views in the style of ISO 6410-3:2021 Table 1, with the hexagon-socket and hexalobular head-view marks of the drive-marks spec, reusing the views mechanism from batch A1.

**Architecture:** Batch A1 added `SimplifiedViews` (`catalog/views.py`), `catalog/drive_marks.py` and the `views=` branch of `render_two_views`. This batch adds two mark kinds (one stroked, one filled), a shared side-view socket pocket, an uncut build of each generator, and one `*_views` function per family registered in `SIMPLIFIED_VIEWS`.

**Tech Stack:** Python 3 + build123d 0.11.1 + pytest in the pinned container (`./catalog/run ...`, never on the host); vitest guard on the host.

**Specs:** `docs/superpowers/specs/2026-12-13-head-view-drive-marks.md` (the marks, binding), `docs/superpowers/specs/2026-12-12-drawing-style-toggle-roadmap.md` (batch A, step A2), `catalog/ISO6410-DEVIATIONS.md` (the register this batch extends).

## Global Constraints

- Work only in the dedicated worktree of branch `feature/catalog-iso6410-socket-views`. Never touch the main checkout.
- Catalog Python runs only via `./catalog/run`. Delete `.pytest_cache` after container runs.
- Only these base drawings may change: iso4762, iso14579, din6912, din7984, iso14580, din7991, iso7380, din913, din914, din915, din916, iso7379 (in `catalog/out/` and `static/images/standards/`), plus the manifest sha256 values for them and their aliases. Every other SVG, including the 7 slotted drawings, stays byte-identical.
- `READY_THREADED_FAMILIES` stays empty; every threaded family keeps `ready: false`.
- `data/image-mappings.json`, `src/lib/data/standards-generated.ts` and app code stay untouched.
- Thread lines are out of scope (step A3). Side views draw no thread.
- No dimension changes are planned. If one turns out wrong, the 2-public-tables rule applies and the change is reported.
- Conventional Commits, body lines <= 100 chars; stage files by explicit path; comments max 3 lines (module header max 10); do not push.

## Review Focus

1. Every drawing outside the 12 is byte-identical after a rebuild.
2. Marks match the spec: hexagon socket = hollow regular hexagon, one corner up, across corners `0.62 D`, stroked with the visible pen; hexalobular = solid six-lobe shape, one lobe up, built as the spec describes (`ra = 0.35 D`, `rb = 0.55 ra`, `rl = 0.24 ra`, tangent concave arcs). "Up" is checked in the written SVG image, not only in model coordinates.
3. The renderer refuses a `DriveMark` whose `head_d` does not match the drawn head.
4. No drawing of the 12 has a `Hidden` group, a projected socket, a chamfer edge or a tip chamfer; set-screw points follow deviation D1 below.
5. Side-view pockets sit at the right width and depth and end on the real head surface (flat, countersunk top, button dome).
6. No two base drawings of one family are the same; din6912 / din7984 and din913 / din916 stay apart.
7. A second `build_catalog` + `integrate` run changes nothing.

---

### Task 1: Hexagon-socket and hexalobular marks

**Files:** Modify `catalog/drive_marks.py`, `catalog/render.py`, `catalog/tests/test_drive_marks.py`, `catalog/tests/test_render.py`.

- New kinds `"hex_socket"` and `"hexalobular"`. Keep `mark_polygons(mark, dot)` for filled shapes (empty for `hex_socket`) and add `mark_outlines(mark, dot) -> tuple[tuple[Point, ...], ...]`: closed outlines (first point not repeated) to be stroked with the visible pen (empty for slot, cross and hexalobular).
- Hexagon: regular, one corner on the +y axis of head-view drawing coordinates, circumradius `0.31 D` (`HEX_ACROSS_CORNERS_RATIO = 0.62`).
- Hexalobular: one polygon; outer radius `ra = 0.35 D`, inner `rb = 0.55 ra`, lobe radius `rl = 0.24 ra`, lobe centres at `ra - rl` on six axes with one on +y, each pair of neighbouring lobes joined by a concave arc tangent to both that passes through radius `rb` on the valley axis. Sample arcs within `ARC_TOLERANCE_DOTS * dot` as the slot does.
- Renderer: draw `mark_outlines` on `Visible` (closed polylines) and `mark_polygons` on `Solid`; create the `Solid` layer only when there is a filled polygon. Check that the head-view bounding-box width equals `front_mark.head_d` within `max(1e-3 * head_d, 0.01)` and raise `ValueError` otherwise (review finding on batch A1).
- [ ] **Step 1: Tests first:** hexagon has 6 vertices on the circle `0.31 D`, a vertex on +y, equal sides; hexalobular: 6-fold symmetric, max radius `ra`, min radius `rb` (on the valley axes), a lobe tip on +y, simple polygon (no self-intersection), every point inside the head circle; the renderer puts the hexagon on `Visible` as one closed path and writes no `Solid` group for it; a hexalobular render has a filled `Solid` path; a mismatched `head_d` raises; the 7 slotted drawings still render byte-identically (the existing byte test).
- [ ] **Step 2:** Run: the new tests fail. **Step 3:** Implement; full catalog suite green.
- [ ] **Step 4:** Render a probe of each new mark with `rsvg-convert` and look: corner up, lobe up, mark centred in the head circle.
- [ ] **Step 5:** Commit: `feat(catalog): add the hexagon-socket and hexalobular head-view marks`

### Task 2: Uncut builds of the socket, set and shoulder screws

**Files:** Modify `catalog/models/socket_screw.py`, `catalog/models/set_screw.py`, `catalog/models/shoulder_screw.py` and their tests.

- Each generator gets `cut_drive: bool = True`. With `False` the socket is not cut; validation is unchanged (the same inputs are accepted and rejected).
- [ ] Tests first: uncut volume equals the volume of the same screw plus the socket prism (or: uncut volume > cut volume, and the top face of the uncut head is one full disc); the default is unchanged (committed drawings byte-identical before Task 3 rewires anything).
- [ ] Commit: `feat(catalog): build socket, set and shoulder screws with the socket uncut`

### Task 3: The three families in simplified views

**Files:** Modify `catalog/views.py`, `catalog/models/socket_screw.py`, `catalog/models/set_screw.py`, `catalog/models/shoulder_screw.py`, `catalog/models/_registry.py`, tests. Regenerate the 12 base SVGs and the manifest, then `integrate`.

Shared helper in `catalog/views.py`:

```python
def socket_pocket(half_width: float, z_floor: float, surface_z) -> tuple
    # Two flanks at x = ±half_width from z_floor up to surface_z(half_width), and the floor
    # line between them at z_floor: 3 side-view segments.
```

Per family (`<family>_views(**shape) -> SimplifiedViews`), one uncut part for both views, built without `tip_chamfer`:

- `socket_screw_views`: `front_mark = DriveMark("hex_socket" | "hexalobular", dk)`. Pocket half-width: across corners / 2 = `socket_af / √3` for hex (the head view shows the hexagon corner up, so the side view sees it across corners); `socket_af / 2` for lobular (the modelled lobe tip). Floor at `k - socket_depth`. `surface_z`: `k` for cylindrical and countersunk heads, the dome for the button head.
- `set_screw_views`: `front_mark` for the hex socket with `head_d = d`. Pocket at the socket end (`z` from `length - socket_depth` to `length`). Points (deviation D1): flat → square end; cone and dog → the point outline as modelled; cup → the body drawn with a square end plus the recess as two segments from the mouth (`±point_d / 2` on the end face `z = 0`) to the apex on the axis (`z = point_h`).
- `shoulder_screw_views`: head, shoulder and thread envelope as modelled, square end, the hex pocket in the head; `front_mark` with `head_d = dk`.
- Hexagon pocket: only the two flanks and the floor. Table 1 row 3 also draws the two inner facet lines; they are left out because at label size they fill small pockets solid (measured in the batch A design: 0.7 dot of white on iso7379, 1.0 to 1.2 on din7984, din7991 and iso7380). Record this as a deviation (Task 5).
- Registry: add the three families to `SIMPLIFIED_VIEWS`. `set_screw.py`'s header says it is self-contained; importing `catalog.views` and `catalog.drive_marks` is fine, update the header.
- [ ] **Step 1: Tests first:** each `*_views` keeps the bounding box of the screw without its chamfer, has no socket cut, and returns the right mark kind and `head_d`; pocket segments per head type (cylindrical, countersunk, button) and for the set and shoulder screws at the right `x` and `z`; the cup segments; flat set screw has a square end; the registry lists the four families.
- [ ] **Step 2:** Run: fails. **Step 3:** Implement; full suite green.
- [ ] **Step 4:** `./catalog/run python -m catalog.build_catalog` then `./catalog/run python -m catalog.integrate`; `git diff --stat` shows only the 12 base SVGs (both folders) and the manifest; `pnpm exec vitest run --project server src/lib/data/catalog-drawings.test.ts` passes.
- [ ] **Step 5:** Look at all 12 as 1-bit rasters fitted into the label slot and at 900 px, next to the "before" renders.
- [ ] **Step 6:** Commit: `feat(catalog): draw socket, set and shoulder screws in simplified views`

### Task 4: Guards for the new families

**Files:** Modify `catalog/tests/test_simplified_drawings.py`, `catalog/tests/test_render.py`.

- The guard "every simplified drawing has a filled `Solid` mark" no longer holds for a hexagon socket. Replace it with: every simplified base drawing carries the mark its data asks for: a filled black `Solid` path for slot, cross and hexalobular; a closed six-vertex path on `Visible` centred on the head for a hexagon socket (and no `Solid` group). Take the expected kind from the data (`shape["drive"]`, or the family for set and shoulder screws) through a small helper, not by re-rendering.
- Extend the byte-for-byte render test with one base drawing per new family (for example iso4762, iso14579, din916, iso7379), plus at least one socket screw whose socket depth is not `k/2` (din6912, din7984, din7991, iso14580 or iso7380): iso4762 and iso14579 have depth `k/2`, so a pocket floor drawn at `socket_depth` instead of `k - socket_depth` renders them unchanged.
- The existing guards (no `Hidden` group; no two base drawings of a family alike; every registered family has a base drawing) cover the new families automatically; confirm they run over them.
- [ ] Tests first where a guard changes; show each new guard failing on a deliberately broken copy, then restore. Commit: `test(catalog): guard the simplified socket, set and shoulder drawings`

### Task 5: Documentation

**Files:** Modify `catalog/ISO6410-DEVIATIONS.md`, `catalog/README.md`.

- Extend the register to the three families. At least: the hexagon socket is a hollow hexagon in the head view instead of the row 3 three-line star (pointer to the spec); hexalobular has no Table 1 symbol and gets the spec's six-lobe mark; the head-view socket mark is sized from the head diameter, not the socket (so din6912 and din7984 have the same head view and differ in the side view only); the side-view hexagon pocket leaves out the two inner facet lines (reason and numbers above); set-screw points are drawn (D1: cone and dog as outline, cup as two lines), where clause 4.1 and row 10 draw both ends square, because otherwise din913 to din916 are one drawing; button and countersunk heads combine row 3 with a head row Table 1 does not have. Keep each reason to one line and point to the spec instead of restating it.
- README: name the three families where it lists what has simplified views.
- [ ] Commit: `docs(catalog): extend the ISO 6410-3 deviation register to socket, set and shoulder screws`

## Out of scope

- Thread lines and the print test (step A3), marking any family ready.
- The head-view stub that runs into the side-view axis across the gap (a follow-up that changes every drawing).
- Any app-side change.
