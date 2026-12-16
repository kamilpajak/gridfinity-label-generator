# Batch A print test: how to print and judge the strip

One tape strip decides on paper what a screen cannot show for the 19 driven-screw drawings of
roadmap batch A (`docs/superpowers/specs/2026-12-12-drawing-style-toggle-roadmap.md`). It has
six groups:

| Group   | Question it answers                                                                        |
| ------- | ------------------------------------------------------------------------------------------ |
| 1       | Do the 19 drawings, as they would ship, read on a 12 mm label?                             |
| 2, 3    | Are thread lines drawn, and with which pen (1.5 or 2.0 printed dots)?                      |
| 4, 5, 6 | Which head-view centre lines read best with each drive mark: stubs, a full cross, or none? |

A "printed dot" is one pixel of the 360 dpi label printer, 0.0706 mm.

## Build the strip

Run both steps from the repository root:

```bash
./catalog/run python -m catalog.qa.print_test_batch_a   # in the container: SVG cells + index.json
node catalog/qa/build-print-test-batch-a.mjs            # on the host: the PNG
```

The second step needs Playwright's Chromium (`pnpm exec playwright install chromium` once).
Everything lands in `catalog/out/print-test/batch-a/`, which git ignores:

- `strip-batch-a-360dpi.png`: the strip to print.
- `strip-batch-a-360dpi.html`: the page the strip was rendered from, to look at on screen.
- `index.json`: every group, and for each column its top and bottom cell (drawing id, variant,
  thread shift, head size), in tape order. Each group 1 cell records its printed head diameter
  (`head_dots`), and `mark_heads` names the smallest and the median of the 19, the two head
  sizes of groups 4 to 6.

The Node step prints a JSON report with the strip's size (`png_mm`) and where each cell sits
(`placed_dots`). Today the strip is 4684 x 142 pixels, 330.5 x 10.0 mm on tape.

## Print

Print the PNG at 100 % on 12 mm tape, the same way the pen-weight strip was printed (see "Line
style" at the top of `catalog/render.py`). The PNG is the printable area of the tape: 10 mm
tall, 360 dpi stamped in the file, no white border. So:

- Place the image at its own size. Do not use "fit to tape" or any other scaling.
- Do not add a margin of your own; the printer adds the tape margin.
- Check the print with a ruler: the strip must be as long as its `png_mm` width (330.5 mm),
  within about 1 mm, and each group bar 4 mm tall. A strip that is longer or shorter was
  scaled, and every dot on it is wrong; print it again.

Only the printed tape counts. The screen shows grey edges that the 1-bit printer cannot make.

## Read the strip

- Each group starts with solid vertical bars: one bar for group 1, two bars for group 2, and
  so on. Bars, not digits, because a digit that small is the very thing under test.
- After the bars come the columns of that group, left to right. Each column holds two cells,
  one above the other: read the top cell, then the bottom cell.
- In groups 1 to 3 a column is 11.4 mm wide, the image slot the app gives a drawing on a 35 mm
  label. Each drawing has exactly the size it prints at in that slot (fitted into the full
  11.4 x 10 mm); it is only moved into the top or bottom part of the column. A cell holds the
  head view (the circle on the left; the socket end on a set screw) and the side view (right).
- In groups 4 to 6 each cell is a bare head view at its true printed size, and a column is
  only as wide as the mark with its centre lines.
- No cell is scaled to fit. Every column pair fits the 10 mm tape height with at least 0.5 mm
  between the two cells, so each column holds two drawings (group 1 column 10 holds one,
  because 19 is odd).

| Bars | Column | Top cell                                  | Bottom cell                               |
| ---- | ------ | ----------------------------------------- | ----------------------------------------- |
| 1    | 1      | din84                                     | din85                                     |
| 1    | 2      | din963                                    | din964                                    |
| 1    | 3      | iso7045                                   | iso7046                                   |
| 1    | 4      | iso7047                                   | iso4762                                   |
| 1    | 5      | iso14579                                  | din6912                                   |
| 1    | 6      | din7984                                   | iso14580                                  |
| 1    | 7      | din7991                                   | iso7380                                   |
| 1    | 8      | din913                                    | din914                                    |
| 1    | 9      | din915                                    | din916                                    |
| 1    | 10     | iso7379                                   | (empty)                                   |
| 2    | 1      | iso7045, 1.5-dot thread lines             | iso7045, the same, half a dot down        |
| 2    | 2      | iso4762, 1.5-dot thread lines             | iso4762, the same, half a dot down        |
| 2    | 3      | din916, 1.5-dot thread lines              | din916, the same, half a dot down         |
| 2    | 4      | iso7379, 1.5-dot thread lines             | iso7379, the same, half a dot down        |
| 3    | 1      | iso7045, 2.0-dot thread lines             | iso7045, the same, half a dot down        |
| 3    | 2      | iso4762, 2.0-dot thread lines             | iso4762, the same, half a dot down        |
| 3    | 3      | din916, 2.0-dot thread lines              | din916, the same, half a dot down         |
| 3    | 4      | iso7379, 2.0-dot thread lines             | iso7379, the same, half a dot down        |
| 4    | 1      | slot, 27.4-dot head, stubs                | slot, 39.2-dot head, stubs                |
| 4    | 2      | cross, 27.4-dot head, stubs               | cross, 39.2-dot head, stubs               |
| 4    | 3      | hollow hexagon, 27.4-dot head, stubs      | hollow hexagon, 39.2-dot head, stubs      |
| 4    | 4      | six-lobe, 27.4-dot head, stubs            | six-lobe, 39.2-dot head, stubs            |
| 5    | 1      | slot, 27.4-dot head, full cross           | slot, 39.2-dot head, full cross           |
| 5    | 2      | cross, 27.4-dot head, full cross          | cross, 39.2-dot head, full cross          |
| 5    | 3      | hollow hexagon, 27.4-dot head, full cross | hollow hexagon, 39.2-dot head, full cross |
| 5    | 4      | six-lobe, 27.4-dot head, full cross       | six-lobe, 39.2-dot head, full cross       |
| 6    | 1      | slot, 27.4-dot head, no lines             | slot, 39.2-dot head, no lines             |
| 6    | 2      | cross, 27.4-dot head, no lines            | cross, 39.2-dot head, no lines            |
| 6    | 3      | hollow hexagon, 27.4-dot head, no lines   | hollow hexagon, 39.2-dot head, no lines   |
| 6    | 4      | six-lobe, 27.4-dot head, no lines         | six-lobe, 39.2-dot head, no lines         |

**Group 1 — the drawings as they would ship** (no thread lines), in family order: slotted
screws (din84 to iso7047), socket screws (iso4762 to iso7380), set screws (din913 to din916)
and the shoulder screw (iso7379). The drive mark to expect: a slot band on din84, din85,
din963 and din964; a cross (×) on iso7045, iso7046 and iso7047; a six-lobe mark on iso14579
and iso14580; a hollow hexagon on all the others.

**Groups 2 and 3 — thread lines.** Both groups hold the same four drawings, one per column,
left to right: iso7045, iso4762, din916, iso7379. The top cell is the drawing as placed, the
bottom cell the same drawing moved half a printed dot down. Which dot rows a thin line prints
on depends on where the line falls on the dot grid (its phase), and on a label that phase
changes with the label length, the QR code and the image's place. The two rows show the two
extremes: the same line can print one dot row thicker or thinner in one row than in the other.
Both cells of a column start on a whole dot, so the half dot is the only difference.

Thread lines are two lines inside the shank outline, parallel to the axis, along the
threaded length only (on iso7379 not on the plain shoulder). Each sits 4.5 printed dots in from
the outline, centre to centre (`THREAD_MIN_INSET_DOTS` in `catalog/render.py`; 3.97 on din916,
capped to clear the socket pocket), so about 2 to 2.5 dots of white remain between each
thread line and the outline. The half dot keeps a thread line off the outline's dot phase, so
a thin pen cannot print as thick as the outline merely because of where the drawing lands.

The outline is drawn with 2.5 dots (`VISIBLE_DOTS`). ISO 6410-1 (clause 3.2.1) draws the thread
root line thin against a thick outline, so 2.5 is not a candidate: the outline next to each
thread line is the reference for "thinner". Group 1 shows the same four drawings without
thread lines: iso7045 in column 3 (top), iso4762 in column 4 (bottom), din916 in column 9
(bottom) and iso7379 in column 10.

**Groups 4 to 6 — the head-view marks and their centre lines.** Each cell is a bare head
circle with its drive mark, drawn by the same code as the catalog (`catalog/drive_marks.py`,
`catalog/render.py`) with the shipped pens. Columns, left to right: slot, cross, hollow
hexagon, six-lobe. Top row: a 27.4-dot head, the smallest printed head of the 19 drawings
(iso4762 and iso14579). Bottom row: a 39.2-dot head, their median (din913 to din916). The
builder measures both on the drawings and writes them to `index.json` (`mark_heads`: 27.415
and 39.164 dots today). The three groups hold the same marks on the same heads in the same
places; only the centre lines differ:

- **Group 4, stubs (as shipped):** four stubs outside the circle, each `HEAD_STUB_DOTS` (5)
  printed dots long from the circle. This is what every batch A drawing prints today (row 3 of
  `catalog/ISO6410-DEVIATIONS.md`).
- **Group 5, full cross:** the centre lines run through the head as a full cross, as ISO 6410-3
  Table 1 draws them, and `CENTER_OVERHANG_DOTS` (3) past the circle, as the catalog draws the
  head view of a drawing without simplified views. A filled mark (slot, cross, six-lobe) paints
  over the centre lines, and the centre lines paint over the hollow hexagon, in the same order
  as a served drawing. On the 27.4-dot row each arm is shorter than one long dash of the chain,
  so the cross prints as two continuous lines. On the 39.2-dot row the chain gaps are 1.7 dots,
  and the round ends of the dashes almost close them. A served drawing at those sizes would
  print the same, so judge the cross as it prints.
- **Group 6, no lines:** the head circle and the mark only, with no head-view centre lines.

The shipped stubs replaced a full cross because the cross merged with the marks on screen
(`docs/superpowers/specs/2026-12-13-head-view-drive-marks.md`); groups 4 to 6 check that choice
on paper.

## Decide

**Group 1.** For each of the 19 drawings check two things:

1. The drive mark is recognisable as the one it should be: slot, cross, hexagon or six-lobe.
2. The side view is readable:
   - a socket pocket shows as an outline with white inside, not as a black block;
   - on din916 the two cup-point lines at the point end are visible;
   - on iso7047 the cross lines inside the raised head (the lens) are visible.

A drawing that fails is listed with what failed.

**Groups 2 and 3.** The candidate pen is the thinner one at which, on all four drawings and
in both rows of every column:

- both thread lines print as continuous lines, with no breaks, and
- each thread line stays separated by white from the outline (and, on din916, from the
  socket pocket), and
- each thread line reads visibly thinner than the outline.

A pen that passes in one row only fails: the result depends on the phase, and a label can
print either one. If neither pen qualifies, thread lines stay off and row 10 of
`catalog/ISO6410-DEVIATIONS.md` becomes permanent. A pen of 2.0 needs its own row in that
register: the thread line is then thicker than the thin pen of row 8 (1.5 dots). Group 1 is
the reference: it shows the same drawings without thread lines.

**Groups 4 to 6, the marks.** At 27.4 dots (top row) each mark must be told apart from the
other three by its shape alone, not by its place in the row. Judge this in group 4 first,
because group 4 is what ships. A mark that is confused with another fails; name the pair. The
bottom row (39.2 dots) shows whether a failure goes away on a larger head.

On the default label the marks print on these heads (`head_dots` in `index.json`):

| Mark           | Drawings                           | Printed head (dots) |
| -------------- | ---------------------------------- | ------------------- |
| hollow hexagon | 10 socket, set and shoulder screws | 27.4 to 39.2        |
| six-lobe       | iso14579, iso14580                 | 27.4 to 30.1        |
| slot           | din84, din85, din963/964           | 42.2 to 49.0        |
| cross          | iso7045, iso7046/7047              | 45.1 to 47.7        |

So both rows are smaller than any real slot or cross head; group 1 shows those at their real
size. When you report a confused pair, name the sizes.

**Groups 4 to 6, the centre lines.** For each mark compare the three cells in the same column
and row: stubs (group 4), full cross (group 5) and no lines (group 6). Pick the one that reads
best, the 27.4-dot row first:

- **Stubs** win when the head still reads as a centred circle and each 5-dot stub reads as a
  short axis, not as a burr on the circle.
- **Full cross** wins when the mark keeps its shape with the cross through it and does not
  look like another mark (name that mark if it does).
- **No lines** win when the head reads at least as well without the stubs.

Answer one more question with the stubs: are 3 dots enough for the side-view axis? Every side
view in group 1 has its axis running `CENTER_OVERHANG_DOTS` (3) past the outline at both ends.
Check that it reads as an axis end, not as a defect. The review of the dot-based centre lines
(#220) flagged thin edge-on parts (washers and rings, for example din988): there the same 3
dots are all of the axis that shows past the outline, a nub of about 2.5 dots. This strip has
no edge-on part, so judge the 3-dot ends on the screws and say whether such a nub would read.

The result goes back into `catalog/render.py`: stubs keep `HEAD_STUB_DOTS`; a full cross or no
lines changes the head view of every simplified drawing and row 3 of
`catalog/ISO6410-DEVIATIONS.md`. Report the choice per mark; if the marks disagree, say which
one decides.

## What to send back

One line per question, for example:

```text
drawings: all 19 pass
thread pen: 2.0
marks: all four distinct at 27.4
centre lines: stubs for all four at 27.4
side axis: 3 dots read as an axis end
```

or, when something fails:

```text
drawings: din6912 pocket prints as a black block; iso7047 lens lines lost
thread pen: none qualifies
marks: hexagon and six-lobe confused at 27.4, distinct at 39.2
centre lines: no lines for hexagon and six-lobe; stubs for slot and cross; cross hides the
  six-lobe at 27.4
side axis: 3 dots look like a bump; need 5
```

Switching thread lines on (a thread pen passed by `build_catalog`) is a follow-up change that
starts from these lines. Marking families ready (`READY_THREADED_FAMILIES` in
`catalog/models/_registry.py`) also waits for the roadmap decision on the meaning of "follows
ISO 6410-3" (row 10 of `catalog/ISO6410-DEVIATIONS.md`); these results inform it but do not
make it.
