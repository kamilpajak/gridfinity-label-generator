# Catalog: Simplified Views for Slotted and Cross-Recess Screws (ISO Batch A1) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Draw the 7 base drawings of the `slotted_screw` family in both views in the style of ISO 6410-3:2021 Table 1, with the head-view drive marks decided in the drive-marks spec, and give the renderer a views mechanism the other screw families (batch A2) can reuse.

**Architecture:** A family can hand the renderer a `SimplifiedViews` object (new module `catalog/views.py`): the part for each view, a drive mark for the head view, and straight segments for the side view. Drive-mark geometry lives in a new pure-Python module `catalog/drive_marks.py` and is turned into filled shapes on a new `Solid` SVG layer by the renderer, because only the renderer knows how many drawing millimetres one printed dot is. Families without simplified views render byte-identically to today.

**Tech Stack:** Python 3 + build123d 0.11.1 + pytest in the pinned container (`./catalog/run ...`, never on the host); vitest guard on the host.

**Specs:** `docs/superpowers/specs/2026-12-13-head-view-drive-marks.md` (the marks, binding), `docs/superpowers/specs/2026-12-12-drawing-style-toggle-roadmap.md` (ISO batches, readiness gate).

## Global Constraints

- Work only in the dedicated worktree of branch `feature/catalog-iso6410-slotted-views`. Never touch the main checkout.
- Catalog Python runs only via `./catalog/run`. Delete `.pytest_cache` after container runs.
- Only the `slotted_screw` drawings may change: the 7 base SVGs in `catalog/out/` and `static/images/standards/`, and the manifest's sha256 values for them and their aliases. Every other SVG stays byte-identical (check with `git diff --stat` after a rebuild).
- `READY_THREADED_FAMILIES` stays empty: the family becomes ready only after the print test (batch A3). Every manifest entry keeps `ready: false` for threaded families.
- `data/image-mappings.json`, `src/lib/data/standards-generated.ts` and app code stay untouched.
- Thread lines are out of scope (batch A3). Side views draw no thread.
- Every dimension committed as tabulated is confirmed by at least 2 independent public tables; a representative value is named as representative in the entry's `source`. Source strings name public sources only. Verify domain facts with the Perplexity MCP tools and cite the sources in the task report (not in code).
- Conventional Commits, body lines <= 100 chars; stage files by explicit path; comments max 3 lines (module header max 10); do not push.

## Review Focus

1. A family without simplified views renders byte-identically (the 118 non-slotted base drawings do not change on rebuild).
2. The marks match the spec: slot band width `max(4.5 dots, 0.16 D)`, × bars `0.56 D` long and `max(4.0 dots, 0.16 D)` wide, turned 45 degrees; the floors really apply on a small head; the mark never leaves the head circle.
3. No simplified drawing has a `Hidden` group, a chamfer circle, a screw-end chamfer, or a projected recess.
4. Head-view centre lines exist only outside the head circle; side-view centre line unchanged.
5. The side-view cross lines sit at `±drive_m / 4` and end on the real head surface for each head type.
6. `python -m catalog.build_catalog` exits non-zero when an entry fails.
7. A second `build_catalog` + `integrate` run changes nothing.

---

### Task 1: Drive-mark geometry

**Files:** Create `catalog/drive_marks.py`, `catalog/tests/test_drive_marks.py`.

No build123d import. Coordinates are head-view drawing coordinates with the head centre at `(0, 0)`, in drawing millimetres. `dot` is the length in drawing millimetres of one printed dot.

```python
@dataclass(frozen=True)
class DriveMark:
    kind: str        # "slot" or "cross" in this batch; batch A2 adds the socket kinds
    head_d: float

def mark_polygons(mark: DriveMark, dot: float) -> tuple[tuple[tuple[float, float], ...], ...]
    # closed outlines (first point not repeated) to be filled black
```

- Slot: one polygon. A band of width `w = max(4.5 * dot, 0.16 * head_d)` along the 45-degree line through the centre, rising to the right (from `(-r, -r)` towards `(r, r)` direction, the direction of today's slot line), cut off by the head circle: its two ends follow the circle (sample the arcs finely enough that no point is more than `dot / 12` from the true arc).
- Cross: one 12-point polygon. A plus of two bars, each `0.56 * head_d` long and `max(4.0 * dot, 0.16 * head_d)` wide, rotated by 45 degrees.
- Name every ratio and floor as a module constant matching the spec. Unknown `kind` raises `ValueError`.

- [ ] **Step 1: Tests first** (one concept per test): band width at a large head equals `0.16 D`; at a small head (`D = 20 dot`) equals the floor; every slot point lies within the head circle (tolerance 1e-9) and the band reaches the circle at both ends; the slot axis is at +45 degrees; cross bar length and width, floor on a small head, 12 points, symmetric under 90-degree rotation, arms on the diagonals; unknown kind rejected.
- [ ] **Step 2:** Run `./catalog/run python -m pytest -q catalog/tests/test_drive_marks.py`: fails (module missing).
- [ ] **Step 3:** Implement. Run again: passes.
- [ ] **Step 4:** Commit: `feat(catalog): add the head-view drive marks for slot and cross recess`

### Task 2: Renderer support for simplified views

**Files:** Create `catalog/views.py`; modify `catalog/render.py`, `catalog/tests/test_render.py`.

```python
# catalog/views.py (no build123d import)
def side_point(z: float, x: float) -> tuple[float, float]       # model (z, x) -> side view (u, v) = (-z, x)
def side_segment(z1, x1, z2, x2) -> tuple[tuple[float, float], tuple[float, float]]

@dataclass(frozen=True)
class SimplifiedViews:
    front_part: object                 # projected in the head view
    side_part: object                  # projected in the side view
    front_mark: DriveMark | None = None
    side_symbols: tuple = ()           # ((u1, v1), (u2, v2)) segments in the side-view frame
```

`render_two_views(part, preset, out_path, gap_mm=4.0, views: SimplifiedViews | None = None)`. The `front_part`, `front_symbols` and `front_hidden` parameters are removed (only the slotted family used them).

With `views`:

- The head view projects `views.front_part`, the side view `views.side_part`. Both lose their hidden edges before any bounding box is taken.
- The side projection passes `look_at=(0, 0, 0)` so the side frame is exactly `u = -z, v = x` (build123d otherwise aims at the part's centre and tilts the view). Confirm the keyword against build123d 0.11.1 in the container.
- `side_symbols` are shifted by the same offset as the projected side edges and drawn on `Visible`.
- `front_mark` polygons are computed with `dot = dots_to_drawing_mm(1.0, visible_weight)` and drawn as filled shapes on a new layer `Solid`: pure black fill, no visible stroke. Find out in the container how build123d 0.11.1 `ExportSVG` writes a filled face (for example `add_layer("Solid", fill_color=(0, 0, 0), ...)` with a `Face` built from the polygon) and check the written SVG element. If no stroke can be avoided, use a stroke of at most 0.1 dot and say so in the report.
- Head-view centre lines: only the four parts outside the head-view bounding box, from its edge outward by the usual extension `ext`. The side-view centre line and every size computation (`ext`, `geometry_width`, `geometry_height`, pen weights) are unchanged.
- Symbols and marks must lie inside the projected outline; bounding boxes come from projected edges only.

Without `views` the output is byte-identical to today.

- [ ] **Step 1: Tests first**, replacing the three tests that use `front_*` arguments: with `views=None` a family's output is byte-identical to what it was before the change (for example: the build of a hex-nut fixture equals the committed `catalog/out/iso4032.svg` when given the same shape, or a sha256 recorded before your change); a `SimplifiedViews` render has no `Hidden` group; the side symbols appear once on `Visible`, shifted with the side view; `side_part` is projected in place of `part`; the `Solid` layer exists, is filled black, and holds the mark polygons; head-view centre lines lie wholly outside the head circle while the side-view centre line still crosses the side view; the head outline is one closed circle (keep the cheese and countersunk cases, add a cheese case with `crown_r`).
- [ ] **Step 2:** Run the render tests: the new ones fail.
- [ ] **Step 3:** Implement. Run the whole catalog suite: only tests that depend on the removed `front_*` parameters may fail at this point, and Task 3 rewires them; list them in the report.
- [ ] **Step 4:** Commit: `feat(catalog): render simplified head and side views with filled drive marks`

### Task 3: Slotted screw in simplified views

**Files:** Modify `catalog/models/slotted_screw.py`, `catalog/models/_registry.py`, `catalog/build_catalog.py`, `catalog/tests/test_slotted_screw.py`, `catalog/tests/test_build_catalog.py`, `catalog/tests/test_readiness.py` if it needs it. Regenerate the 7 slotted base SVGs and the manifest, then `integrate`.

```python
def slotted_screw_views(**shape) -> SimplifiedViews
```

- One part for both views: the screw with `cut_drive=False`, built without `tip_chamfer` and without `crown_r` (ISO 6410-3 clause 4.1: no chamfers, no screw-end shape). din84 then shows one head circle.
- `front_mark = DriveMark(shape["drive"], shape["dk"])`.
- Side view, slot: no symbol (Table 1 rows 4, 6, 8 draw no slot in the side view).
- Side view, cross: two segments parallel to the axis at `x = ±drive_m / 4` (Table 1 rows 5, 7, 9 draw them half a cross-line length apart). Their extent per head type:
  - countersunk (row 9): `z` from 0 to `k`;
  - raised (row 7): across the lens only, from `z = k` to the lens surface at `x`;
  - pan (row 5): from `surface_z(x) - drive_t` to `surface_z(x)`, where `surface_z` is the real pan profile at radius `x` (use `_pan_arc`: flat top `k` where `x <= cx`, otherwise the arc);
  - cheese (row 5): from `k - drive_t` to `k`.
- Registry: replace `AXIAL_VIEWS` / `axial_view` with `SIMPLIFIED_VIEWS = {"slotted_screw": slotted_screw_views}` and `simplified_views(family, shape) -> SimplifiedViews | None`. Delete `slotted_screw_axial_view` and `_SYMBOL_ANGLES_DEG` and rewrite their tests against `slotted_screw_views`.
- `build_catalog.build`: pass `views=simplified_views(family, shape)` to `render_two_views`.

- [ ] **Step 1: Tests first:** `slotted_screw_views` keeps `dk` and `k` (bounding box) and has no recess (volume equals the uncut screw); no `crown_r` circle and no tip chamfer edge; slot → no side symbols; cross side segments for each of the four head types at the right `x` and `z` (use the real `_pan_arc` surface for pan); the registry returns `None` for a family without views; the build test for din85 asserts there is no `Hidden` group; the build test that looked for the slot line asserts one `Solid` polygon instead.
- [ ] **Step 2:** Run: the new tests fail.
- [ ] **Step 3:** Implement. Run the full catalog suite: passes.
- [ ] **Step 4:** `./catalog/run python -m catalog.build_catalog`, then `./catalog/run python -m catalog.integrate`. `git diff --stat`: only the 7 slotted base SVGs (in both `catalog/out` and `static/images/standards`) and `catalog/out/manifest.json` change. `pnpm exec vitest run --project server src/lib/data/catalog-drawings.test.ts` passes.
- [ ] **Step 5:** Rasterise all 7 (`rsvg-convert -w 900`) and look at them: one head circle, the mark inside it, centre-line stubs outside it, side view with no hidden lines and the cross lines where the rules say.
- [ ] **Step 6:** Commit: `feat(catalog): draw slotted and cross-recess screws in simplified views`

### Task 4: Cross-recess data and the raised-head depth guard

**Files:** Modify `catalog/models/slotted_screw.py`, `catalog/dimensions/slotted_screws.json`, `catalog/tests/test_slotted_screw.py`, `catalog/tests/test_slotted_screws_data.py`; regenerate if a drawing changes.

- The recess-depth guard compares `drive_t` with `k`, but a raised head's recess starts at the lens apex `k + raised_f`. Make it compare with the head's top (`k + raised_f` for raised, `k` otherwise). Test first: a raised head with `k - 0.1 <= drive_t < k + raised_f - 0.1` is accepted; one at `k + raised_f - 0.1` is rejected; other heads unchanged.
- Check with at least 2 public sources: ISO 7046 M10 cross recess diameter `m` (the data has 10.1, described as tabulated but never checked); ISO 7047 M10 recess penetration depth (the data has a representative 4.0 because the old guard rejected the table value). Correct each value with its sources, or mark it representative in `source`. The side-view cross lines move with `drive_m`, so rebuild and integrate if a value changes.
- [ ] Commit: `fix(catalog): measure the raised-head recess depth from the lens apex`

### Task 5: Build exit status and drawing guards

**Files:** Modify `catalog/build_catalog.py`, `catalog/tests/test_build_catalog.py`; create `catalog/tests/test_simplified_drawings.py`.

- `python -m catalog.build_catalog` exits non-zero when `report["failed"]` is not empty (exit 1), after printing the report. Factor the entry point into `main() -> int` so it is testable without a subprocess.
- New tests on the committed output (`catalog/out/manifest.json` + SVGs): every base drawing of a family in `SIMPLIFIED_VIEWS` has no `Hidden` group and has a `Solid` group; within each such family no two base drawings have the same `Visible` + `Solid` content (compare the normalised element lists, not file bytes).
- [ ] Tests first, then implement. Commit: `feat(catalog): fail the catalog build when an entry fails`, and `test(catalog): guard the simplified slotted drawings` (two commits).

### Task 6: Documentation

**Files:** Modify `catalog/README.md`; create `catalog/ISO6410-DEVIATIONS.md`.

- README: replace the paragraph on the `AXIAL_VIEWS` axial view with the views mechanism (`SimplifiedViews`, `SIMPLIFIED_VIEWS`, the `Solid` layer, head-view centre stubs, camera on the origin) in at most two short paragraphs, pointing to the drive-marks spec; fix any other mention of `AXIAL_VIEWS`, `front_hidden` or hidden lines that is no longer true for the slotted family; mention the non-zero exit of `build_catalog`.
- Deviation register: one table (`#`, deviation, reason, applies to) for the slotted family as now drawn. At least: head-view drive marks are solid shapes sized for print instead of Table 1 lines (spec); the cross mark does not state type H or Z; head-view centre lines are stubs outside the head; symbol sizes come from the head diameter (head view) and `drive_m` (side view); cross lines on a pan head end on the real head surface, where row 5 draws a flat cylinder head; head on the left in the side view (Table 1 has it on the right); pen ratio 2.5 : 1.5 dots instead of 2 : 1; round line ends; head shapes follow the product standard; thread lines not drawn yet (pending the print test). Say that batch A2 extends the register.
- [ ] Commit: `docs(catalog): document the simplified views and their deviations from ISO 6410-3`

## Out of scope

- Socket, set and shoulder screws (batch A2), thread lines and the print test (batch A3), marking any family ready.
- Phillips and Pozidriv marks (designed in the spec, used by a later app feature).
- Any app-side change.
