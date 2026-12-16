# Catalog: Centre-Line Overhang and View Gap in Printed Dots — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stop the centre lines and the gap between the two views from shrinking every drawing on the label. Today the centre-line overhang is 8% of the largest view (at least 1.5 mm) and the gap is a fixed 4 mm of drawing, so on a 35 x 12 mm label they take 5.6-11.6 printed dots per overhang and 5-31 dots of gap, and on 71 of 125 drawings the head-view centre line runs into the side-view axis (on 25 it reaches into the head circle). Both become fixed lengths in printed dots, like the pens.

**Architecture:** One change in `catalog/render.py`, applied to every family: overhang and gap are given in printed dots and solved together with the pens, then all 125 drawings are rebuilt.

**Tech Stack:** Python 3 + build123d 0.11.1 + pytest in the pinned container (`./catalog/run ...`); vitest guard on the host.

**Measured before planning** (all 125 committed SVGs, model of the label solver for 35 x 12 mm, one text line): overhang 3 dots with the gap at 2 x 3 + 6 = 12 dots gives a printed-size gain of +2.2 / +9.4 / +34.7 % (min / median / max) and shrinks no drawing; the largest gains are small parts whose 4 mm gap is a fifth of their width (din472 about +33 %). A 3-dot head-view stub on the simplified screws prints as a 1-2 dot bump on the circle (looks like a print defect), so those stubs get their own, longer default until the print test decides.

## Global Constraints

- Work only in the worktree of branch `feature/catalog-dot-based-centre-lines`. Never touch the main checkout.
- Catalog Python only via `./catalog/run`; delete `.pytest_cache` afterwards.
- `data/image-mappings.json`, `src/` app code: untouched. `READY_*` sets unchanged.
- Every SVG may change (that is the point); the manifest and `static/images/standards/` follow through `integrate`. A second build + integrate changes nothing.
- Conventional Commits, body lines <= 100 chars, explicit paths, comments max 3 lines (module header max 10), `pnpm exec prettier --write` on changed Markdown. Do not push.

## Review Focus

1. Overhang, head-view stubs and the white between the two views' centre-line tips measure, in printed dots on the 11.4 x 10 mm reference slot, exactly the constants below on every committed drawing.
2. No centre line of one view enters the bounding box of the other view.
3. The pens still print 2.5 / 2.0 / 1.5 dots in the reference slot (the pen solve now includes dot-sized lengths: it must converge).
4. No drawing becomes smaller in the reference slot than on master.
5. Simplified and non-simplified families both follow the new rule; the drive marks, thread code and print tools are untouched.

---

### Task 1: Dot-based overhang, stubs and gap in the renderer

**Files:** `catalog/render.py`, `catalog/tests/test_render.py`.

- Replace `_CENTER_EXT_FRAC` / `_CENTER_MIN_EXT_MM` with:
  - `CENTER_OVERHANG_DOTS = 3.0`: how far a centre line runs past the outline (side-view axis at both ends; the full cross of a head/face view without simplified views).
  - `HEAD_STUB_DOTS = 5.0`: length of the four head-view stubs of a simplified drawing (they start at the outline). Pending the print test, which compares stubs, a full cross and no head-view lines. The stub also sets the head view's side of the gap, so a simplified drawing's gap is 5 + 3 + 6 = 14 dots, not the 12 measured above. At 6 dots (15-dot gap) 9 of the 19 simplified drawings print smaller than on master (din7991 -1.35 %), against Review Focus 4; at 5 dots none does (din7991 +0.11 %).
  - `VIEW_CLEARANCE_DOTS = 6.0`: white between the tip of the head view's right-hand centre line and the tip of the side view's left-hand axis.
- The gap between the views is no longer a parameter in drawing millimetres: it is (front-view right overhang) + (side-view left overhang) + `VIEW_CLEARANCE_DOTS`, in printed dots. Remove the `gap_mm` parameter of `render_two_views` (no caller passes it).
- The pens are solved from the drawing's total extent, which now contains lengths given in dots, and a dot's length in drawing millimetres depends on the pen: solve the pair by fixed-point iteration (start from the extent without dot lengths, iterate until the visible pen changes by less than 1e-9 mm, raise if it does not converge in 50 steps). Rounding of the pens stays as today.
- Keep `_head_view_stubs(bbox, ext)` and `_centerline_coords(bbox, ext, cross)` signatures (other branches use them).
- [ ] Tests first: on a simplified and on a non-simplified render, measure in printed dots (with the drawing's own `visible_weight`) the side-axis overhang at both ends, the cross overhang, the stub length, and the white between the tips across the gap: each equals its constant (tolerance 0.01 dot); no Center segment of the head view has a point inside the side view's bounding box and vice versa; the pens print 2.5 / 1.5 dots; the solve raises on a non-converging input (monkeypatch). Red, then implement, then green.
- [ ] Commit: `feat(catalog): set centre-line overhang and the view gap in printed dots`

### Task 2: Rebuild and guard the catalog

**Files:** regenerate every `catalog/out/*.svg`, `catalog/out/manifest.json`, `static/images/standards/*.svg`; `catalog/tests/test_simplified_drawings.py` or a new `catalog/tests/test_centre_lines.py`.

- `./catalog/run python -m catalog.build_catalog`, then `./catalog/run python -m catalog.integrate`. `pnpm exec vitest run --project server src/lib/data/catalog-drawings.test.ts` passes.
- New guard over the committed drawings (all 125 base SVGs): the two views' centre-line tips are at least `VIEW_CLEARANCE_DOTS` apart in printed dots, and no Center line enters the other view's box.
- Compare with master: every base drawing's geometry (outline without centre lines) fitted into the 11.4 x 10 mm slot is at least as large as on master; report min / median / max gain. Build a 1-bit contact sheet of all 125, master against new, for the review (scratch, not committed).
- [ ] Commit: `build(catalog): regenerate the drawings with dot-based centre lines` and, separately, `test(catalog): guard the gap between the views' centre lines`.

### Task 3: Documentation

**Files:** `catalog/README.md`, `docs/superpowers/specs/2026-12-13-head-view-drive-marks.md`, `catalog/ISO6410-DEVIATIONS.md` if a row becomes untrue.

- README: the overhang and gap paragraphs (the "fills 86-93%" figure and the reason the view box hugs the drawing) state the new rule and the measured fill; keep "dropping the centre lines was tried and rejected" true or correct it.
- Spec, "Centre lines in the head view": stubs are `HEAD_STUB_DOTS` long, a pending choice the print test settles; point to the constant, do not restate numbers twice.
- [ ] Commit: `docs(catalog): describe centre lines and the view gap in printed dots`

## Out of scope

- The pen width of drawings that the app places above the text (a separate fix).
- The print strip of PR #219: it is rebuilt after this lands.
