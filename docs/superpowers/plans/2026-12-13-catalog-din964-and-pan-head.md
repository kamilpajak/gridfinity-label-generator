# Catalog Fixes: DIN 964 / DIN 966 Naming and the Pan Head Profile — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix two errors in the `slotted_screw` catalog family before its drawings are simplified: a base drawing filed under the wrong DIN number, and a pan head drawn with the wrong profile.

**Architecture:** Data-only rename in `catalog/dimensions/slotted_screws.json` for the first fix; a new head profile in `catalog/models/slotted_screw.py` for the second. Both end with a rebuild and `integrate`, which is now a pure sync of the served SVGs.

**Tech Stack:** Python 3 + build123d + pytest in the pinned container (`./catalog/run ...`, never on the host); vitest guard on the host.

**Spec:** `docs/superpowers/specs/2026-12-12-drawing-style-toggle-roadmap.md` (ISO batch A, preparatory fixes). Shape rule: `CLAUDE.md`, "Generative Asset Catalog — Shape Fidelity".

## Global Constraints

- Work only in the dedicated worktree of branch `bugfix/catalog-din964-and-pan-head`. Never touch the main checkout.
- Catalog Python runs only via `./catalog/run`. Delete `.pytest_cache` after container runs.
- Every dimension that is committed as tabulated is confirmed by at least 2 independent public tables; a representative value is named as representative in the entry's `source`. Source strings name public sources only.
- Verify domain facts with the Perplexity MCP tools and cite the sources in the task report (not in code).
- `data/image-mappings.json` and `src/lib/data/standards-generated.ts` stay untouched. No app code changes. `READY_THREADED_FAMILIES` stays empty.
- Only `slotted_screw` drawings may change. Every other SVG stays byte-identical.
- `build_catalog` does not delete stale files from `catalog/out/`: remove a renamed drawing's old SVG there by hand. `python -m catalog.integrate` then syncs `static/images/standards/`.
- Conventional Commits, body lines <= 100 chars; stage files by explicit path; comments max 3 lines; do not push.

## Review Focus

1. After the rename every one of ISO 2010, DIN 964, ISO 7047, DIN 966 resolves to a drawing with the right drive (slot for 2010/964, cross for 7047/966).
2. No manifest key disappears that an app standard id uses (`iso2010`, `iso7047` stay).
3. The served set follows the manifest: `din966.svg` is gone from `static/` and `catalog/out/`, `din964.svg` exists in both.
4. The new pan profile keeps `dk` and `k` exactly (bounding box) and the slot / cross recess still cuts into material.
5. A second `build_catalog` + `integrate` run changes nothing.

---

### Task 1: File the slotted raised countersunk drawing under DIN 964

**Files:**

- Modify: `catalog/dimensions/slotted_screws.json`, `catalog/tests/test_slotted_screws_data.py`
- Regenerate: `catalog/out/manifest.json`, `catalog/out/din964.svg` (new), `catalog/out/din966.svg` (delete), the same two in `static/images/standards/`

**Facts to confirm first (2 public sources each, cite in the report):** DIN 964 = slotted raised countersunk head screw = ISO 2010; DIN 966 = cross-recessed raised countersunk head screw = ISO 7047. The app data already says so (`data/standards-config.json`: ISO 2010 ↔ DIN 964, ISO 7047 ↔ DIN 966).

**Target data:**

| Key       | Becomes                                                                                                                                |
| --------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| `din964`  | base: the current `din966` shape (`head: raised`, `drive: slot`), `source` rewritten for DIN 964 / ISO 2010 with re-checked dimensions |
| `iso2010` | `alias_of: din964`                                                                                                                     |
| `din966`  | `alias_of: iso7047`, `source` says DIN 966 is the cross-recessed raised countersunk screw                                              |

- [ ] **Step 1: Update the data tests first** in `test_slotted_screws_data.py`: bases are `din84, din85, din963, din964, iso7045, iso7046, iso7047`; aliases include `iso2010 -> din964` and `din966 -> iso7047`; `din964` is `("raised", "slot")`. Add `test_din966_is_the_cross_recessed_screw`: the entry is an alias whose base has `drive == "cross"`.
- [ ] **Step 2:** Run `./catalog/run python -m pytest -q catalog/tests/test_slotted_screws_data.py`. Expected: the changed tests fail.
- [ ] **Step 3:** Edit `slotted_screws.json` to the target data. Re-check `dk`, `k`, `raised_f`, slot width and depth for M10 against 2 public DIN 964 / ISO 2010 tables; keep, correct or mark each value in `source`.
- [ ] **Step 4:** `./catalog/run python -m catalog.build_catalog`; delete `catalog/out/din966.svg`; `./catalog/run python -m catalog.integrate` (expected output: `copied 1, removed 1`, `removed din966.svg`).
- [ ] **Step 5:** Checks: `catalog/out/din964.svg` is byte-identical to the old `din966.svg` unless a dimension was corrected (say which); manifest still has 247 + 1 = 248 entries with `iso2010`, `iso7047`, `din964`, `din966`; full catalog suite passes; `pnpm exec vitest run --project server src/lib/data/catalog-drawings.test.ts` passes.
- [ ] **Step 6:** Commit: `fix(catalog): file the slotted raised countersunk screw under DIN 964`

### Task 2: Draw the pan head with its real profile

**Files:**

- Modify: `catalog/models/slotted_screw.py`, `catalog/dimensions/slotted_screws.json` (din85, iso7045: new shape fields + `source`), `catalog/tests/test_slotted_screw.py`, `catalog/tests/test_slotted_screws_data.py` if fields change
- Regenerate: `din85.svg`, `iso7045.svg` in `catalog/out/` and `static/images/standards/`, `catalog/out/manifest.json`

**Problem:** `_head_solid(head="pan")` returns `_spherical_cap(r, 0.0, k)`: a spherical cap springing from the bearing face, i.e. a mushroom. The legacy rasters and ISO 6410-3 Table 1 row 4 show a head with a short near-cylindrical or slightly tapered side and a flat or low-domed top.

**Facts to establish first (cite in the report):** the real profile of DIN 85 / ISO 1580 (slotted pan head) and of ISO 7045 / DIN 7985 (cross-recessed pan head) from dimensioned vendor drawings or the open-source FreeCAD Fasteners Workbench data: side shape, top shape, and which dimensions are tabulated for M10 (`dk`, `k`, top radius `rf`, edge radius, any top diameter). The two standards may differ; model each as it is.

**Interfaces:**

- `_head_solid` keeps its signature; the `pan` branch builds the researched profile as one revolved (x, z) meridian. New optional shape parameters are added to `slotted_screw(...)` only if the profile needs a tabulated value (for example `pan_rf`), each validated like the existing ones, each `None`-safe so existing callers work.
- A value that no public table gives is a module constant named `_PAN_...` with a one-line comment saying it is representative.

- [ ] **Step 1: Write the failing tests** in `test_slotted_screw.py` (follow its `_solid_at` probe style, fixture `PAN`):
  - `test_pan_head_has_a_side_wall`: material exists just inside the rim at mid head height (`_solid_at(part, dk/2 - 0.4, 0, k/2)`), which the spherical cap fails.
  - `test_pan_head_keeps_its_envelope`: bounding box X size == `dk`, max Z == `k` (1 decimal).
  - `test_pan_head_top_is_not_a_full_dome`: no material at the rim radius near the top (`not _solid_at(part, dk/2 - 0.2, 0, k - 0.2)`) only if the researched profile has a rounded or tapered top edge; otherwise assert what the research found and say so in the test name.
  - The existing slot and cross tests for the pan head still pass.
- [ ] **Step 2:** Run `./catalog/run python -m pytest -q catalog/tests/test_slotted_screw.py`. Expected: the new side-wall test fails on the spherical cap.
- [ ] **Step 3:** Implement the profile. Update the `din85` and `iso7045` entries and their `source` strings (which values are tabulated, which representative, which public sources).
- [ ] **Step 4:** Rebuild and integrate. `git status --short catalog/out static` lists only `din85.svg`, `iso7045.svg` (both folders) and `manifest.json`.
- [ ] **Step 5:** Render the two drawings to PNG for a visual check (`rsvg-convert -w 900`) next to the legacy rasters `static/images/standards/din_85.png` and `din_7985.png`; describe the comparison in the report and give the PNG paths.
- [ ] **Step 6:** Full catalog suite, `pnpm lint`, `pnpm check`, `pnpm test:unit --run --project server` pass.
- [ ] **Step 7:** Commit: `fix(catalog): draw the pan head with a side wall instead of a spherical cap`

## Out of scope

- Simplified (ISO 6410-3) views and drive marks: next PR.
- The wrong legacy PNGs some app standards point at.
