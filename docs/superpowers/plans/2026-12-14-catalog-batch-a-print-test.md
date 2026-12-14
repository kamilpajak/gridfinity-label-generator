# Catalog: Thread Lines and the Batch A Print Test (ISO Batch A3) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give the simplified screw drawings optional thread lines (ISO 6410-3 Table 1 draws them in every screw side view), and produce print-test strips that let the owner decide on tape (a) whether the 19 batch A drawings are legible and (b) whether thread lines are drawn and at which pen. Nothing that ships changes in this PR.

**Architecture:** `SimplifiedViews` gains `side_threads` (geometry only). The renderer draws them on a `Thread` layer only when called with a thread pen, so `build_catalog` output stays byte-identical. Print-test tools in `catalog/qa/` render the variants and compose 360 dpi PNG strips for 12 mm tape, the same way the pen-weight strip (`catalog/qa/build-print-test.mjs`) was made.

**Tech Stack:** Python 3 + build123d 0.11.1 + pytest in the pinned container (`./catalog/run ...`, never on the host); Node (playwright + sharp, already dev dependencies) for the strip.

**Specs:** `docs/superpowers/specs/2026-12-12-drawing-style-toggle-roadmap.md` (batch A, step A3), `catalog/ISO6410-DEVIATIONS.md` (row 10: thread lines not drawn yet), `docs/superpowers/specs/2026-12-13-head-view-drive-marks.md`.

## Global Constraints

- Work only in the worktree of branch `feature/catalog-iso6410-print-test`. Never touch the main checkout.
- Catalog Python runs only via `./catalog/run`. Delete `.pytest_cache` after container runs.
- **No served drawing changes.** After a rebuild, every SVG in `catalog/out/` and `static/images/standards/` and `catalog/out/manifest.json` are byte-identical to origin/master.
- `READY_THREADED_FAMILIES` stays empty. Marking families ready is a later PR, after the owner prints the strips.
- Print-test output goes to `catalog/out/print-test/batch-a/` (git-ignored). Commit the tools and the how-to, not the PNGs.
- Conventional Commits, body lines <= 100 chars; stage files by explicit path; comments max 3 lines (module header max 10); `pnpm exec prettier --write` on changed Markdown/JS; do not push.

## Review Focus

1. `build_catalog` output is byte-identical with and without this PR.
2. Thread lines sit inside the outline, never cross a socket pocket, a drive symbol or the head, and run only along the threaded length.
3. The inset rule: `max(0.15 d, THREAD_MIN_INSET_DOTS)` centre to centre from the outline, capped by `ThreadRun.max_inset`.
4. The strips are at true size (360 dpi, 10 mm tall images in an 11.4 mm slot) and each group is identifiable on tape without reading text.
5. The how-to gives decision rules a person can apply to the printed tape without this conversation.

---

### Task 1: Thread lines in the renderer

**Files:** Modify `catalog/views.py`, `catalog/render.py`, `catalog/tests/test_render.py`, `catalog/tests/test_views.py`.

```python
@dataclass(frozen=True)
class ThreadRun:
    z_from: float            # model z of one end of the threaded length
    z_to: float              # model z of the other end
    radius: float            # outline (major) radius of the threaded section
    max_inset: float | None = None   # cap on the inset in drawing mm (keeps clear of a pocket)

# SimplifiedViews gains: side_threads: tuple = ()

def render_two_views(..., views=None, thread_dots: float | None = None) -> None
```

- With `thread_dots` set and `views.side_threads` non-empty, each run becomes two continuous lines parallel to the axis at `v = ±(radius - inset)`, from `u = -z_from` to `u = -z_to`, shifted with the side view, on a new layer `Thread`: pure black, continuous, pen `thread_dots` printed dots (`dots_to_drawing_mm(thread_dots, visible_weight)`).
- `inset = max(THREAD_INSET_RATIO * 2 * radius, dots_to_drawing_mm(THREAD_MIN_INSET_DOTS, visible_weight))`, then `min(inset, max_inset)` when a cap is given. `THREAD_INSET_RATIO = 0.15` (the Table 1 proportion), `THREAD_MIN_INSET_DOTS = 4.0` (at 0.15 d alone the thread line leaves under one dot of white next to a 2.5-dot outline on the default label).
- With `thread_dots=None` (the default) nothing is drawn and no `Thread` layer is written: output byte-identical to today.
- [ ] Tests first: default output byte-identical for a family with `side_threads`; with a pen, the `Thread` group exists, is black, has the right stroke width in printed dots, two lines per run at the right `v` and `u`; the dot floor wins on a small screw and 0.15 d on a large one; `max_inset` caps it; no `Thread` group when there are no runs.
- [ ] Commit: `feat(catalog): draw optional thread lines in the simplified side view`

### Task 2: Thread runs for the four batch A families

**Files:** Modify `catalog/models/slotted_screw.py`, `catalog/models/socket_screw.py`, `catalog/models/set_screw.py`, `catalog/models/shoulder_screw.py` (their `*_views`), tests.

- slotted and socket screws: one run over the whole shank, `z` from `-length` to `0`, radius `d_shank / 2`. The data holds no thread length (deviation: full-length thread, no thread-end line; add it to the register in Task 4).
- set screw: one run over the body, radius `d / 2`, from the point end (`z = 0`, or `z = point_h` for cone and dog points) to `z = length`, with `max_inset` = half the distance between the outline and the socket pocket flank, so the line clears the pocket.
- shoulder screw: one run over the thread envelope only, `z` from `-(shoulder_len + thread_len)` to `-shoulder_len`, radius `d_thread / 2`.
- [ ] Tests first: run extents and radii per family and per set-screw point; the set-screw cap keeps the thread line between the outline and the pocket flank; with the default renderer call the committed drawings are unchanged (the byte tests stay green).
- [ ] Commit: `feat(catalog): give the driven screws their threaded lengths`

### Task 3: Print-test strips for batch A

**Files:** Create `catalog/qa/print_test_batch_a.py`, `catalog/qa/build-print-test-batch-a.mjs`, `catalog/tests/test_print_test_batch_a.py`.

The Python step (container) writes SVGs and an `index.json` to `catalog/out/print-test/batch-a/`; the Node step (host) composes PNG strips at 360 dpi, 12 mm tape, every drawing fitted contain-style into the 11.4 x 10 mm slot. Reuse the layout, bar markers and ink cropping of `catalog/qa/build-print-test.mjs` (share code where it is simple; do not change what that script outputs).

Strips (each a separate PNG, each group introduced by solid bars as in the pen-weight strip):

1. **Strip A — the drawings as they would ship.** All 19 batch A base drawings without thread lines, grouped by family (bars: 1 slotted, 2 socket, 3 set, 4 shoulder), in a fixed documented order.
2. **Strip B — thread lines.** Five drawings: iso7045 (smallest head), iso4762, din7984, din916, iso7379; each without thread and with thread at 1.5, 2.0 and 2.5 dots. Group = one pen (bars: 1 none, 2 = 1.5, 3 = 2.0, 4 = 2.5).
3. **Strip C — the four head-view marks at the smallest head.** Slot band, cross ×, hollow hexagon, six-lobe mark, each on a head circle of 27.1 printed dots with the head-view centre stubs, drawn through `catalog/drive_marks.py` at the real dot size (not a separate implementation), plus the same four at 38 dots.

- The Python step prints a JSON summary (files, groups, order). `index.json` lists every cell with its drawing id and variant, so the tape can be read back without this conversation.
- [ ] Tests (container): the Python step on a temporary output directory writes the expected files; strip A cells equal the served SVGs byte for byte; strip B "none" cells equal the served SVGs and the thread cells differ only by a `Thread` group; strip C marks use `mark_polygons` / `mark_outlines`.
- [ ] Run both steps; read each PNG; record width in mm and dots in the report.
- [ ] Commit: `feat(catalog): add the batch A print-test strips`

### Task 4: How-to and register

**Files:** Create `catalog/qa/PRINT-TEST-BATCH-A.md`; modify `catalog/README.md`, `catalog/ISO6410-DEVIATIONS.md`.

- How-to: the two commands; how to print (the PNGs are 360 dpi and 10 mm tall: print at 100 % on 12 mm tape, the way the pen-weight strip was printed); how to read each strip (bars → group, order of cells); and decision rules:
  - Strip A: for each drawing, is the drive mark recognisable (slot / cross / hexagon / six-lobe) and is the side view readable (pocket not a black block, cup lines visible, iso7047 lens lines visible)? A drawing that fails is listed with what failed.
  - Strip B: the thinnest pen at which both thread lines print continuously and stay separated from the outline by white on all five drawings is the candidate. If no pen qualifies, threads stay off and register row 10 becomes permanent.
  - Strip C: each mark must be told apart from the other three at 27.1 dots.
  - What to send back: one line per strip.
- README: one paragraph pointing to the how-to and saying thread lines exist but are off until the decision.
- Register: row 10 now says thread lines are implemented and off pending the print test; add the full-length-thread / no-thread-end-line deviation for slotted and socket screws (applies only if threads are switched on).
- [ ] Commit: `docs(catalog): explain how to print and judge the batch A test strips`

## Out of scope

- Switching thread lines on, and adding families to `READY_THREADED_FAMILIES` (a follow-up PR after the print).
- The head-view stub that runs into the side-view axis.
- 9 mm tape.
