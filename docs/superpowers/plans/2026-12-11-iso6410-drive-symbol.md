# ISO 6410-3 Drive Symbol in the Axial View — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Draw the screw drive of every `slotted_screw` drawing as the ISO 6410-3 Table 1 simplified symbol in the axial (head) view, produced by the normal catalog build, tested, and served.

**Architecture:** `slotted_screw.py` gains `slotted_screw_axial_view(**shape)` returning the uncut screw plus the symbol segments. `_registry.py` maps families to such an optional axial-view function; `build_catalog.py` passes its result to the existing `render_two_views(..., front_part=, front_symbols=)`. A consistency test pins `static/images/standards/*.svg` to `catalog/out/manifest.json`.

**Tech Stack:** Python 3, build123d, pytest — run **only** in the pinned container via `./catalog/run`. Never run catalog Python on the host.

**Spec:** the review of the uncommitted ISO 5845 preview (2026-12-11). Normative reference: ISO 6410-3:2021, clause 4.2 and Table 1 (rows 4–11). Summary of what the table shows, for this plan:

- slot, head view: one thick line at 45° (lower-left to upper-right) across the whole head diameter;
- cross recess, head view: a small × at 45° and 135°, about half the head diameter, not touching the rim.

## Global Constraints

- Branch `feature/iso6410-drive-symbol`, stacked on `feature/svg-catalog-app-integration` (PR #142). Never commit to either branch's base directly.
- Pre-warm the container once before the first timed step: `./catalog/run python -c "print(1)"`.
- Cite **ISO 6410-3:2021 Table 1** in code and docs. Do not cite ISO 5845-1: it covers symbolic hole/fastener crosses in assembly drawings, not drive shapes.
- Only the 7 `slotted_screw` drawings (din84, din85, din963, din966, iso7045, iso7046, iso7047) and `catalog/out/manifest.json` may change in `catalog/out/` and `static/images/standards/`. Every other SVG stays byte-identical.
- Do not change line weights, dash patterns, hidden-line output, the side view, or any other family. Those are out of scope (see "Out of scope").
- Do not commit `catalog/qa/preview_iso5845.py`, `catalog/qa/open-contours.mjs`, `catalog/out/iso5845-preview/`, `catalog/spike/out/*`, or `docs/superpowers/plans/2026-07-14-nuts-lock-catalog.md`. They are untracked work the maintainer keeps locally.
- Conventional Commits; body lines ≤ 100 characters (commitlint).
- Code comments: max 3 lines; no restating the code.

## Review Focus

1. A countersunk head (din963, din966) is widest at its top rim: the uncut head must give one whole circle of radius `dk/2` in the axial view, and the symbol must end on it. Pinned in Task 2 (`test_axial_view_head_outline_is_one_closed_circle`, parametrised over cheese and countersunk).
2. Cross recess with `drive_m` missing → the axial-view function must raise `ValueError`, not draw a zero-length ×. Pinned in Task 1.
3. A family with no axial-view entry (every non-slotted family) must render byte-identically to today. Pinned in Task 3 (`test_build_output_unchanged_for_family_without_axial_view`).
4. An alias entry whose base is a `slotted_screw` must reuse the base SVG with the symbol (no second render path). Covered by the existing alias pass; Task 4's consistency test catches a mismatch.
5. Re-running build + integrate twice must be idempotent: the consistency test passes after either run. Task 4, step 6.

---

### Task 0: Commit the maintainer's starting point

**Files:** Modify (already modified in the working tree): `catalog/models/slotted_screw.py`, `catalog/render.py`

- [ ] **Step 1:** In both docstrings, replace the ISO 5845-1 reference with "ISO 6410-3 Table 1 (simplified representation)". Change nothing else.
- [ ] **Step 2:** Run `./catalog/run python -m pytest -q catalog/tests`. Expected: all pass (528 at the time of writing).
- [ ] **Step 3:** Commit only these two files:

```bash
git add catalog/models/slotted_screw.py catalog/render.py
git commit -m "feat(catalog): let the axial view take an uncut part and drive symbols"
```

### Task 1: Axial-view geometry for slotted screws

**Files:**

- Modify: `catalog/models/slotted_screw.py`
- Test: `catalog/tests/test_slotted_screw.py` (use its `CHEESE`, `CSK`, `CROSS` fixtures and `_solid_at`)

**Interfaces:**

- Produces: `slotted_screw_axial_view(**shape) -> tuple[Part, tuple[tuple[tuple[float, float], tuple[float, float]], ...]]` — accepts exactly the `slotted_screw` keyword arguments; returns `(slotted_screw(**shape, cut_drive=False), segments)`. Segments are in front-view coordinates, centred on (0, 0).
- Constant: `_SYMBOL_ANGLES_DEG = {"slot": (45.0,), "cross": (45.0, 135.0)}`.

- [ ] **Step 1: Write the failing tests**

```python
def test_uncut_drive_keeps_the_slot_material():
    cut, uncut = slotted_screw(**CHEESE), slotted_screw(**CHEESE, cut_drive=False)
    assert uncut.volume > cut.volume
    assert _solid_at(uncut, 0.0, 0.0, CHEESE["k"] - 0.5, probe=0.3)
    assert not _solid_at(cut, 0.0, 0.0, CHEESE["k"] - 0.5, probe=0.3)

def test_slot_symbol_is_one_45_degree_line_across_the_head():
    _, segs = slotted_screw_axial_view(**CHEESE)
    r = CHEESE["dk"] / 2 / math.sqrt(2)
    assert len(segs) == 1
    (x1, y1), (x2, y2) = segs[0]
    assert [x1, y1, x2, y2] == pytest.approx([-r, -r, r, r], abs=1e-9)

def test_cross_symbol_spans_the_recess_not_the_head():
    _, segs = slotted_screw_axial_view(**CROSS)
    assert len(segs) == 2
    for (x1, y1), (x2, y2) in segs:
        assert math.hypot(x2 - x1, y2 - y1) == pytest.approx(CROSS["drive_m"])
    assert {round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180) for a, b in segs} == {45, 135}

def test_cross_axial_view_without_drive_m_is_rejected():
    with pytest.raises(ValueError):
        slotted_screw_axial_view(**{**CROSS, "drive_m": None})
```

- [ ] **Step 2:** Run `./catalog/run python -m pytest -q catalog/tests/test_slotted_screw.py`. Expected: the three axial-view tests FAIL with `ImportError`/`NameError`; `test_uncut_drive_keeps_the_slot_material` passes (it characterises Task 0's code). Then temporarily make `cut_drive` a no-op, confirm that test FAILS, and restore.
- [ ] **Step 3:** Implement `slotted_screw_axial_view` in `slotted_screw.py`. Half-length is `dk/2` for "slot", `drive_m/2` for "cross". Docstring cites ISO 6410-3:2021 Table 1 in one line.
- [ ] **Step 4:** Run the same command. Expected: all pass.
- [ ] **Step 5:** Commit: `feat(catalog): draw the screw drive as the ISO 6410-3 symbol in the axial view`

### Task 2: Render tests for `front_part` and `front_symbols`

**Files:**

- Test: `catalog/tests/test_render.py` (follow its existing `tmp_path` + `render_two_views(part, DEFAULT_AXIS_Z, str(out))` pattern)
- Modify: `catalog/render.py` only if a test exposes a defect.

**Interfaces:**

- Consumes: `render_two_views(part, preset, out_path, gap_mm=4.0, front_part=None, front_symbols=())` (Task 0); `slotted_screw_axial_view` (Task 1).

- [ ] **Step 1: Write the tests**
  - `test_default_front_arguments_leave_the_output_unchanged`: render a `slotted_screw(**CHEESE)` twice — once plain, once with `front_part=None, front_symbols=()` — and assert identical bytes.
  - `test_front_symbols_are_drawn_once_on_the_visible_layer`: render with `front_symbols=(((-1.0, -1.0), (1.0, 1.0)),)`; parse the SVG; assert exactly one element in the `Visible` group whose endpoints equal (−1, −1) and (1, 1) to 3 decimals, and none in `Hidden` or `Center`.
  - `test_axial_view_head_outline_is_one_closed_circle` (parametrised over `CHEESE`, `CSK`): render the cut part with `front_part, front_symbols = slotted_screw_axial_view(**shape)`; assert the `Visible` group contains a closed path whose points all lie at radius `dk/2` (±0.01) around (0, 0).
- [ ] **Step 2:** Run `./catalog/run python -m pytest -q catalog/tests/test_render.py`. These characterise Task 0's code, so they may pass at once. Prove each can fail: one at a time, (a) make the front view ignore `front_part`, (b) drop `drive_symbols`, (c) put symbols on `Hidden`; each mutation must turn at least one new test red. Restore after each. Record the three results in the commit body.
- [ ] **Step 3:** Commit: `test(catalog): pin the axial-view part and symbol rendering`

### Task 3: Wire the axial view into the build

**Files:**

- Modify: `catalog/models/_registry.py`, `catalog/build_catalog.py:50`
- Test: `catalog/tests/test_build_catalog.py`

**Interfaces:**

- Consumes: `slotted_screw_axial_view` (Task 1).
- Produces: in `_registry.py`, `AXIAL_VIEWS: dict[str, Callable] = {"slotted_screw": slotted_screw_axial_view}` and `axial_view(family: str, shape: dict) -> tuple[Part, tuple] | None` (None when the family has no entry). `build_catalog.build` calls `axial_view` and, when it returns a value, passes `front_part=` and `front_symbols=` to `render_two_views`.

- [ ] **Step 1: Write the failing tests** (build into `tmp_path` from a temporary dimensions dir, as the existing tests do)
  - `test_build_draws_the_drive_symbol_for_a_slotted_screw`: one `slotted_screw` slot entry; assert the SVG's `Visible` group has a segment from (−r, −r) to (r, r), r = dk/2/√2, to 3 decimals.
  - `test_build_output_unchanged_for_family_without_axial_view`: one hex-nut entry (reuse the existing hex-nut test's data); assert its bytes equal a direct `render_two_views(build_part(...), preset, path)` of the same entry.
- [ ] **Step 2:** Run `./catalog/run python -m pytest -q catalog/tests/test_build_catalog.py`. Expected: the slotted test FAILS (no symbol); the hex-nut test passes.
- [ ] **Step 3:** Implement `AXIAL_VIEWS`, `axial_view`, and the `build_catalog.py` call.
- [ ] **Step 4:** Run the full suite: `./catalog/run python -m pytest -q catalog/tests`. Expected: all pass.
- [ ] **Step 5:** Commit: `feat(catalog): render the slotted-screw axial view in the normal build`

### Task 4: Rebuild, integrate, and pin static to the manifest

**Files:**

- Test: `catalog/tests/test_integrate.py`
- Regenerate: `catalog/out/*` (7 SVGs + `manifest.json`), `static/images/standards/*` (same 7)
- Modify: `catalog/README.md` (one short paragraph)

- [ ] **Step 1: Write the failing test** `test_served_svgs_match_the_manifest`: for every distinct `svg` in `catalog/out/manifest.json` `standards`, the file in `static/images/standards/` exists and its sha256 equals the manifest's.
- [ ] **Step 2:** Run it. Expected: FAIL listing exactly the 7 slotted-screw SVGs.
- [ ] **Step 3:** `./catalog/run python catalog/build_catalog.py`, then `./catalog/run python -m catalog.integrate`.
- [ ] **Step 4:** `git status --short catalog/out static data src` must show only the 7 SVGs in each folder plus `catalog/out/manifest.json`. `data/image-mappings.json` and `src/lib/data/standards-generated.ts` unchanged. If anything else changed, stop and report.
- [ ] **Step 5:** Run the full catalog suite; expected all pass. Run `pnpm validate-images`; expected success.
- [ ] **Step 6:** Run build + integrate a second time; `git status` must show no further change.
- [ ] **Step 7:** Add a README paragraph under the render section: the axial view of `slotted_screw` uses the ISO 6410-3 Table 1 symbol via `AXIAL_VIEWS`; din963 and din966 view boxes grow ~0.09 mm because the uncut countersunk rim is wider.
- [ ] **Step 8:** Commit: `feat(catalog): serve the slotted-screw drawings with the ISO 6410-3 drive symbol`

## Out of scope (record in the PR, do not implement)

- Hidden-line output in the axial view (the dashed shank circle that reads as an open arc). A renderer-wide decision.
- Simplifying the side view per Table 1 (no slot notch; cross as three short lines).
- Thread representation and the din84 chamfer edge (ISO 6410-3 4.1) — pre-existing, catalog-wide.
- `catalog/qa/open-contours.mjs` and the preview script.
