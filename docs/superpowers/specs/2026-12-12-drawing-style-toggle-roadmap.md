# Drawing style toggle + ISO 6410-3 drawings — roadmap

Status: proposal, 2026-12-12. Not approved as a whole; the owner has decided the two
points under "Decided by the owner". Supersedes merging #142 and #208 as they are.

## Goal

1. Users can switch between the legacy PNG images and the generated SVG drawings.
2. The generated drawings follow ISO 6410-3:2021 (clause 4.1, 4.2, Table 1).

## Decided by the owner (2026-12-12)

- Only simplified drawings belong in the generated set for threaded parts. Today no
  threaded drawing matches Table 1 in full: the 7 slotted-screw drawings from #208 have a
  simplified head view only, the other 71 are true projections.
- Washers and rings stay on their current SVGs. The norm does not cover them, so they
  enter the generated set as they are.
- The toggle ships last: only when ALL 235 shipped standards have an SVG drawing,
  simplified where the norm applies (variant C). That adds a coverage lane for the 118
  shipped standards that have no generated drawing today.

## Facts the plan rests on

| Fact                                                                    | Value                                          | Verification            |
| ----------------------------------------------------------------------- | ---------------------------------------------- | ----------------------- |
| Shipped standards                                                       | 235                                            | two independent scripts |
| Have both PNG and SVG                                                   | 112                                            | same                    |
| PNG only / SVG only / neither                                           | 44 / 5 / 74                                    | same                    |
| Distinct SVG files / referenced by a shipped standard                   | 125 / 98 (27 unreferenced)                     | checked twice           |
| `catalog/integrate.py` overwrites `image` in `data/image-mappings.json` | on `origin/master:20` and `30bf52d:36`         | checked in the repo     |
| `/e2e/render-comparison` renders no standard image                      | `mode: 'general'`, `showHardwareImage: false`  | checked in the repo     |
| Catalog pytest runs in CI                                               | no                                             | checked in the repo     |
| CI runs on PRs with any base                                            | yes (`on: pull_request:` has no branch filter) | checked in the repo     |
| Cherry-pick `30bf52d..edee9f4` onto restored catalog is clean           | 12 of 12                                       | checked once            |

Why #142 cannot stay: a standard has one `image` field and #142 overwrites the PNG
path with the SVG path. The PNG files still exist in `static/`, but nothing points
at them. A toggle needs both pointers per standard, keyed by standard id (7 PNGs map
to several SVGs, so a filename transform cannot work).

## Toggle design

- **Data.** `image` stays the legacy PNG, byte-identical to master. A new committed map
  (`id -> svg path`, 117 entries: 109 manifest keys + 8 bridges) is joined in
  `src/lib/data/standards.ts` as `drawing?: string`.
- **Seam.** `standards.ts` is the only runtime importer of the generated data. It
  exposes per-style views (`standardsFor(style)`, `getStandardById(id, style)`) with
  `image` already resolved and `imageSet` naming the set used.
- **Style is a REQUIRED parameter** in `BatchLabelRenderOptions`, `BatchRenderOptions`,
  `BatchExportOptions` and `deriveLabelText`, so `pnpm check` flags every missed call
  site (about 9 sites in 6 files). No module-level "current style" variable.
- **Setting.** One global preference in a new localStorage key (`gridscribe_prefs_v1`).
  Not stored in the batch config. The control is always enabled (not tied to the
  Hardware Icon switch, which is per-form while the preference is global).
- **Default.** `classic` (PNG): production ships PNGs today.
- **Readiness gate.** The drawings map lists a standard only when its drawing family is
  marked ready. Unthreaded families (13 families, 47 drawings, 27 shipped standards) are
  ready from the start. A threaded family (30 families, 78 drawings, 90 shipped standards)
  becomes ready in the PR that finishes its ISO batch, so a user never sees a
  non-simplified generated drawing and no drawing changes under a user between releases.
  The ready set lives next to the threaded-family set in `catalog/models/_registry.py`
  and is pinned by a test.
- **Fallback.** Chosen set, else the other set. The picker lists the same standards in
  both modes, so a family that is not ready yet shows its PNG in the generated mode.
- **Old data.** No share links carry images; batches store ids only. No migration.

## PR series (all target `master`, each opened after its dependency merged)

| #   | PR                    | Contents                                                                                                                                                                                                                                                     | Proof                                                                                                                                                        |
| --- | --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 1   | P1 `chore(catalog)`   | Restore `catalog/**`, the 125 SVGs in `static/`, `.gitignore` from `30bf52d`; one new vitest guard: every served SVG matches the manifest sha256                                                                                                             | `git diff origin/master -- src data` shows only the new test; check, lint, unit, e2e, build; catalog pytest in container                                     |
| 2   | I1 `feat(catalog)`    | #208 replayed: cherry-pick `30bf52d..edee9f4`                                                                                                                                                                                                                | tree of `catalog/` and `static/` equals `edee9f4`; pytest in container                                                                                       |
| 3   | P2 `feat(data)`       | Drawings map + `drawing?`, limited to ready families (27 shipped standards at first); `integrate.py` becomes copy-only; README integration steps corrected; bridges table taken from `scripts/catalog-repoint-standards.mjs`; report of unreachable drawings | matrix pinned 112/44/5/74; the map holds exactly the ready families' standards; every `image` ends `.png`; **no `.svg` value in `data/image-mappings.json`** |
| 4   | P3 `refactor(images)` | E2E harness gains a fastener-with-image case (standard id + style params) FIRST; then the seam with style fixed to `classic`; `.svg` resolver branch; dead `AVAILABLE_SVGS` path removed; no user-visible change yet                                         | pixel parity single vs batch for one PNG standard (iso4762) and one generated drawing (din125, a ready washer)                                               |
| 5   | P4 `feat(settings)`   | Prefs store, the control, `UI_TEXT`, CHANGELOG heading for the release (no `package.json` edit; `pnpm release` bumps it)                                                                                                                                     | store load/garbage; e2e waits on conditions: survives reload, both sets pixel-equal single vs batch, batch chip redraws with the form in General mode        |
| 6   | P5 `chore(dev)`       | "served" badge on `/dev/asset-compare` from the new map (~20 lines)                                                                                                                                                                                          | check, lint                                                                                                                                                  |
| 7+  | ISO batches           | see below; **none starts before P2** (they must run `integrate`); each ends by marking its families ready                                                                                                                                                    | per batch                                                                                                                                                    |

Order after the owner's decision: P1, I1, P2, then every ISO batch, and only then P3, P4
and P5. P3 and P4 wait so the app carries no unused seam for months; they are small and
do not block the catalog work. Until P4 ships, production keeps showing PNGs only.

## ISO 6410-3 roadmap

Batches are vertical (one family group, all rules at once, one print test), so a
drawing is regenerated once instead of three times. A batch must cover BOTH views: the
#208 slotted screws are not ready until their side view is simplified too.

| Batch        | Scope                        | Changes                                                                                                        | Gate                                                                                                                                           |
| ------------ | ---------------------------- | -------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| A            | driven screws, 19 drawings   | no tip chamfer; drive marks per `docs/superpowers/specs/2026-12-13-head-view-drive-marks.md`; hidden lines off | print test: the four head-view marks at the smallest head (27.4 dots)                                                                          |
| B            | screws without a drive, 18   | no chamfer edges; hidden lines off                                                                             | visual review                                                                                                                                  |
| C            | nuts, up to 41               | no chamfer edges; hidden lines off; 3/4 thread arc where it fits                                               | **print test first** (arc at 1.5 / 2.0 / 2.5 dots on iso4032, din985, din6923, din980, din315); only about 24 of 37 nuts have room for the arc |
| D (optional) | screw thread lines, up to 37 | thin thread lines in the side view                                                                             | print test first; may be recorded as a deviation instead                                                                                       |

Batch A runs as three PRs: A1 slotted and cross-recess screws, A2 socket, set and shoulder
screws, A3 thread lines on the driven screws plus the batch A print test. A3 takes the
driven screws out of batch D, and until the decision on the meaning of "follows ISO
6410-3" (below) is made, no driven screw is marked ready before A3.

Supporting work, inside the first batch that needs it:

- An explicit set of threaded families in `catalog/models/_registry.py`, with a test
  that every `KNOWN_FAMILIES` key is classified (`hardwareType` is not reliable: 10
  shipped standards have a type that differs from their drawing family).
- A side-view hidden-line switch in the renderer (today only the front view has one).
- A distinguishability test: no two base drawings of one family have an identical
  Visible layer. Without it DIN 913 and DIN 916 set screws collapse into one drawing
  once the chamfer and hidden lines go. Set screws draw their points instead of hidden
  lines (`catalog/ISO6410-DEVIATIONS.md`, row 15).
- `catalog/README.md:167-171` (hidden layer kept on purpose) is rewritten in the PR
  that removes hidden lines.

Outside the norm: 47 unthreaded drawings (washers, rings). Decided: they stay on their
current SVGs, keep their hidden lines, and carry no ISO claim.

## Coverage lane (variant C)

118 shipped standards have no generated drawing: 44 have a PNG only, 74 have no image.

| Part type          | PNG only | No image | Total | ISO 6410-3 applies   |
| ------------------ | -------- | -------- | ----- | -------------------- |
| screw              | 7        | 24       | 31    | yes                  |
| pin                | 19       | 4        | 23    | no                   |
| self-tapping screw | 15       | 6        | 21    | yes (Table 1 row 11) |
| rivet              | 0        | 19       | 19    | no                   |
| washer             | 2        | 10       | 12    | no                   |
| other              | 0        | 8        | 8     | per part             |
| nut                | 1        | 3        | 4     | yes                  |

The split by type comes from one script and was not cross-checked. Work per family
follows the existing catalog workflow (dimensions confirmed by at least 2 public tables,
generator + data + tests, visual checkpoint). New threaded families are built simplified
from the start, so they need no second pass.

Open points this variant raises:

- **Standards with no reliable public dimension table.** The catalog rule is to skip those
  rather than invent numbers (5 washer gaps are recorded as deliberate: din137b, din25201,
  din440r, din440v, din74361c). Under a strict reading of variant C the toggle could never
  ship. Proposed: an exceptions register the owner signs off; a listed standard keeps its
  PNG, or no image, in the generated mode.
- **The 8 bridged standards** show another standard's drawing (for example iso14583 drawn
  as iso7045). Whether a bridge counts as "its own drawing" is the owner's call.
- **Order.** Coverage families and ISO batches are independent after P2 and can
  alternate; simplifying the existing 78 threaded drawings first keeps the conventions
  settled before new threaded families are added.

## Conformance statement and deviation register (needs the owner's sign-off)

Table 1 draws thread lines in every screw row and a thread arc in every nut row. The
catalog draws no thread today, and at 360 dpi on an 11.4 x 10 mm slot a thin thread
line may not print. So the drawings cannot be called "ISO 6410-3 compliant" unless
threads are drawn. Proposed wording: **"drawn in the style of ISO 6410-3 Table 1, with
recorded deviations"**, kept in a `docs/` file. The UI label never states compliance.

Candidate deviations: thread lines on screws (pending print test); thread arc on nuts
with no room; Torx drives (no Table 1 symbol); set-screw points (kept, for
distinguishability); wing nut / wing screw (kept in true shape; the Table 1 schematic
cannot tell wing forms apart, and DIN 315 already shipped wrong once); cap nuts (closed,
no bore).

## Fate of #142 and #208

Close both as superseded once P1 and I1 are open, linking the replacements. Keep both
branches until I1 merges; they are the file source.

## Decisions for the owner

| Decision                                                        | Options                                                     | Recommendation                                                       | Cost if wrong                                            |
| --------------------------------------------------------------- | ----------------------------------------------------------- | -------------------------------------------------------------------- | -------------------------------------------------------- |
| Meaning of "follows ISO 6410-3"                                 | strict (threads drawn) / Table 1 style + deviation register | run the print test in batch C first, then decide; register meanwhile | L rework and alias splits if threads are added late      |
| Fresh series vs reshaping #142                                  | new / in place                                              | new                                                                  | one rebuild cycle; old branches remain as backup         |
| Default style                                                   | classic / generated                                         | classic                                                              | existing users see changed labels                        |
| Setting scope                                                   | global / per label                                          | global; per-label snapshot later if asked                            | saved batches change look on toggle                      |
| iso14583 (hexalobular) shown with a cross drive via a bridge    | include / no drawing / own catalog entry                    | own catalog entry later; include meanwhile                           | wrong drive on one label (the PNG is wrong the same way) |
| Offer the generated set when a QR code shrinks the slot to 4 mm | yes / fall back to classic                                  | not decided; README says everything prints sub-dot there             | unreadable symbols                                       |

## Risks

1. The restored tree in P1 was never built on master. P1 runs the full local suite first.
2. Catalog pytest is not in CI. The vitest hash guard covers drift; container runs go
   in every catalog PR's test plan.
3. Single vs batch layout drift for SVGs (batch measures aspect ratio with a raw
   `new Image()`, single uses the resolver). Covered by the P3 harness case.
4. Work lost in the rebuild. Tree-equality diffs against `30bf52d` and `edee9f4` before
   the old PRs close.
5. Thin lines unprintable. Print tests gate batches A, C and D.
6. The home page is prerendered, so the preference applies after hydration. E2E waits
   on conditions, not time.
7. Draft PR #47 (LBX export) is 237 commits behind master and reads `standard.image`
   at the same sites. It will conflict with P3.

## Not checked

- No test, build, app or catalog container was run while planning.
- SVG rasterisation in Firefox and Safari.
- ISO 6410-1 (thread line rules) was not read; thread-line details come from Table 1 only.
- How many of the 118 uncovered standards have dimensions in at least 2 public tables.
- The 5 standards with no PNG (ISO 4026-4029, ISO 14579) get their first image only when
  their family's batch is done.
