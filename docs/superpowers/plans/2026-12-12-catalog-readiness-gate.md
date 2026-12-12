# Catalog Readiness Gate and Copy-Only Integrate — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let ISO 6410-3 work regenerate and serve catalog drawings without touching what the app shows, and record per family whether its drawings are ready for the generated set.

**Architecture:** `catalog/models/_registry.py` classifies every family as threaded or not and lists the threaded families that are ready; `build_catalog` writes `ready` into each manifest entry. `catalog/integrate.py` becomes a pure sync of `catalog/out/*.svg` into `static/images/standards/` and no longer knows about `data/image-mappings.json`.

**Tech Stack:** Python 3 + pytest in the pinned container (`./catalog/run ...`, never on the host); vitest for the one app-side guard.

**Spec:** `docs/superpowers/specs/2026-12-12-drawing-style-toggle-roadmap.md` (PR "P2", narrowed: the drawings map and the `drawing?` field move to the app PR that consumes them, because the owner ships the toggle last).

## Global Constraints

- Work only in the dedicated worktree of branch `feature/catalog-readiness-gate`. Never touch the main checkout.
- Catalog Python runs only via `./catalog/run`. After each container run delete `.pytest_cache` (Prettier trips on it).
- No SVG may change: `git status --short catalog/out static` must list `catalog/out/manifest.json` only.
- `data/image-mappings.json` and `src/lib/data/standards-generated.ts` stay untouched. No app behaviour changes.
- Threaded families (30): cap_nut, carriage_bolt, castle_nut, collar_nut, cross_hole_nut, eye_bolt, flange_nut, hex_bolt, hex_flange_bolt, hex_nut, knurled_nut, knurled_screw, knurled_screw_high, lock_nut, nib_bolt, prism_head_bolt, set_screw, shoulder_screw, slotted_face_nut, slotted_round_nut, slotted_screw, socket_screw, square_head_bolt, square_nut, stud, t_head_bolt, tslot_nut, turnbuckle_nut, wing_nut, wing_screw.
- Unthreaded families (14): countersunk_toothed_washer, curved_washer, flat_washer, helical_spring_washer, retaining_ring, spherical_seating_washer, spring_washer, square_hole_washer, square_washer, tab_washer, toothed_lock_washer, toothed_lock_washer_internal, wave_washer, wedge_lock_washer.
- Ready today: every unthreaded family; no threaded family (the slotted screws are simplified in the head view only).
- Expected manifest after the rebuild: 247 entries, 74 with `"ready": true`, 173 with `"ready": false`.
- Conventional Commits, body lines <= 100 chars; stage files by explicit path; comments max 3 lines; do not push.

## Review Focus

1. An alias entry takes its readiness from the base drawing's family, not from its own data.
2. A family added to `KNOWN_FAMILIES` without being classified must fail a test, not default silently.
3. `integrate` with one missing source SVG must leave `static/` exactly as it was.
4. `integrate` must never delete or modify a non-SVG file (the legacy PNGs live in the same folder).
5. A second `integrate` run changes nothing.

---

### Task 1: Family classification, readiness, and the manifest flag

**Files:**

- Modify: `catalog/models/_registry.py`, `catalog/build_catalog.py`
- Test: `catalog/tests/test_families.py` (extend if it fits its subject, else create `catalog/tests/test_readiness.py`), `catalog/tests/test_build_catalog.py`, `src/lib/data/catalog-drawings.test.ts`
- Regenerate: `catalog/out/manifest.json`

**Interfaces:**

- Produces in `_registry.py`:
  - `THREADED_FAMILIES: frozenset[str]` — the 30 names above.
  - `READY_THREADED_FAMILIES: frozenset[str] = frozenset()`.
  - `is_ready(family: str) -> bool` — `ValueError` for a family not in `KNOWN_FAMILIES`; `True` for an unthreaded family; for a threaded family, membership in `READY_THREADED_FAMILIES`.
- `build_catalog.build` writes `"ready": is_ready(entry["family"])` for a base entry and copies the base's `ready` into each alias entry.

- [ ] **Step 1: Write the failing tests**
  - `test_every_family_is_classified`: `set(KNOWN_FAMILIES) == THREADED_FAMILIES | EXPECTED_UNTHREADED`, with `EXPECTED_UNTHREADED` spelled out in the test (the 14 names), and the two sets disjoint.
  - `test_ready_threaded_families_are_threaded`: `READY_THREADED_FAMILIES <= THREADED_FAMILIES`.
  - `test_is_ready`: `flat_washer` and `retaining_ring` true; `hex_nut` and `slotted_screw` false; `is_ready("no_such_family")` raises `ValueError`.
  - In `test_build_catalog.py`: a washer entry gets `ready is True`; a hex-nut entry `ready is False`; an alias of a washer base gets `ready is True` (reuse the existing alias fixture pattern).
  - In `catalog-drawings.test.ts`: `it('marks every manifest entry as ready or not')` — every entry's `ready` is a boolean (extend `ManifestEntry` with `ready: boolean`).
- [ ] **Step 2:** Run `./catalog/run python -m pytest -q catalog/tests` and `pnpm exec vitest run --project server src/lib/data/catalog-drawings.test.ts`. Expected: the new tests fail (ImportError / KeyError / undefined), nothing else.
- [ ] **Step 3:** Implement the registry constants, `is_ready`, and the two manifest writes.
- [ ] **Step 4:** `./catalog/run python -m catalog.build_catalog`, then `pnpm exec prettier --write catalog/out/manifest.json`. Check: only `catalog/out/manifest.json` changed; its diff adds one `ready` line per entry and nothing else; 74 true, 173 false.
- [ ] **Step 5:** Both test commands pass. Prove the classification test can fail: temporarily remove one name from `THREADED_FAMILIES`, see `test_every_family_is_classified` fail, restore.
- [ ] **Step 6:** Commit: `feat(catalog): record per family whether its drawings are ready`

### Task 2: `integrate` only syncs the served SVGs

**Files:**

- Modify: `catalog/integrate.py`, `catalog/tests/test_integrate.py`, `catalog/README.md`, `src/lib/data/catalog-drawings.test.ts` (one comment)

**Interfaces:**

- `apply(manifest_path, out_dir, static_dir) -> dict` returning `{"copied": [...], "removed": [...]}`: sorted SVG file names written because they were missing or differed, and sorted `*.svg` names deleted because the manifest no longer lists them. Files already identical are not rewritten and not listed.
- All-or-nothing: every manifest SVG must exist in `out_dir` before anything is copied or removed; otherwise `FileNotFoundError` naming the standard.
- Only `*.svg` directly inside `static_dir` is ever removed. Everything else there is left alone.
- `FAMILY_TO_HARDWARE_TYPE`, `_write_atomically` and every reference to image mappings are deleted.
- `python -m catalog.integrate` prints `copied N, removed M`.

- [ ] **Step 1: Replace the four mapping tests with failing tests** (keep `test_served_svgs_match_the_manifest`)
  - `test_integrate_copies_each_listed_drawing_once`: base + alias sharing one SVG -> one file in static, `copied == ["din125.svg"]`.
  - `test_integrate_reports_nothing_when_static_is_in_sync`: second run returns `{"copied": [], "removed": []}` and the file's mtime is unchanged.
  - `test_integrate_removes_an_unlisted_svg_but_no_other_file`: `stale.svg` is removed and reported; `din_125.png` and a sub-folder containing an `.svg` survive untouched.
  - `test_integrate_touches_nothing_when_a_source_svg_is_missing`: two standards, one source missing -> `FileNotFoundError`; static still holds exactly what it held before (including an unlisted `stale.svg`).
- [ ] **Step 2:** Run `./catalog/run python -m pytest -q catalog/tests/test_integrate.py`. Expected: the four new tests fail (`TypeError` on the signature), the served-SVG test passes.
- [ ] **Step 3:** Rewrite `apply` and `__main__`.
- [ ] **Step 4:** Full catalog suite passes. Run `./catalog/run python -m catalog.integrate`: prints `copied 0, removed 0` and `git status --short` shows no new change.
- [ ] **Step 5: README.** Replace the status note at the top with two sentences (the app serves the legacy PNGs; link to the roadmap). Step 3: the build command is `./catalog/run python -m catalog.build_catalog`. Step 4: `integrate` only copies the drawings to `static/images/standards/` and removes SVGs the manifest no longer lists. Step 5: commit the SVGs and `manifest.json`. Replace everything from "**App integration is live.**" through the `legacy-image-mappings.json` paragraph with a short "Readiness" section: threaded vs unthreaded families, `READY_THREADED_FAMILIES`, the manifest `ready` flag, and that a threaded family is added only when both of its views follow ISO 6410-3 Table 1. Do not describe scripts or files that are not in the repository.
- [ ] **Step 6:** In `catalog-drawings.test.ts` reword the comment above the image-mappings test: nothing in the catalog tooling writes that file any more; the test stays as the guard.
- [ ] **Step 7:** `pnpm lint`, `pnpm check`, `pnpm test:unit --run --project server` pass.
- [ ] **Step 8:** Commit: `feat(catalog): make integrate a pure sync of the served drawings`

## Out of scope

- The drawings map, the `drawing?` field and any app code (app PR, after the ISO and coverage work).
- The 8 bridged standards (owner decision pending).
- A report of drawings no shipped standard uses.
