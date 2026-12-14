# Batch A print test: how to print and judge the strip

One tape strip decides on paper what a screen cannot show for the 19 driven-screw drawings of
roadmap batch A (`docs/superpowers/specs/2026-12-12-drawing-style-toggle-roadmap.md`). It has
five groups:

| Group | Question it answers                                                                             |
| ----- | ----------------------------------------------------------------------------------------------- |
| 1     | Do the 19 drawings, as they would ship, read on a 12 mm label?                                  |
| 2, 3  | Are thread lines drawn, and with which pen (1.5 or 2.0 printed dots)?                           |
| 4     | Can the four head-view drive marks be told apart at the smallest printed head (27.1 dots wide)? |
| 5     | Does each mark stay recognisable with a full centre-line cross through the head?                |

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
  thread shift, head size), in tape order.

The Node step prints a JSON report with the strip's size (`png_mm`) and where each cell sits
(`placed_dots`). Today the strip is 4345 x 142 pixels, 306.6 x 10.0 mm on tape.

## Print

Print the PNG at 100 % on 12 mm tape, the same way the pen-weight strip was printed (see "Line
style" at the top of `catalog/render.py`). The PNG is the printable area of the tape: 10 mm
tall, 360 dpi stamped in the file, no white border. So:

- Place the image at its own size. Do not use "fit to tape" or any other scaling.
- Do not add a margin of your own; the printer adds the tape margin.
- Check the print with a ruler: the strip must be as long as its `png_mm` width (306.6 mm),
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
- In groups 4 and 5 each cell is a bare head view at its true printed size, and a column is
  only as wide as the mark with its centre lines.

| Bars | Column | Top cell                                  | Bottom cell                             |
| ---- | ------ | ----------------------------------------- | --------------------------------------- |
| 1    | 1      | din84                                     | din85                                   |
| 1    | 2      | din963                                    | din964                                  |
| 1    | 3      | iso7045                                   | iso7046                                 |
| 1    | 4      | iso7047                                   | iso4762                                 |
| 1    | 5      | iso14579                                  | din6912                                 |
| 1    | 6      | din7984                                   | iso14580                                |
| 1    | 7      | din7991                                   | iso7380                                 |
| 1    | 8      | din913                                    | din914                                  |
| 1    | 9      | din915                                    | din916                                  |
| 1    | 10     | iso7379                                   | (empty)                                 |
| 2    | 1      | iso7045, 1.5-dot thread lines             | iso7045, the same, half a dot down      |
| 2    | 2      | iso4762, 1.5-dot thread lines             | iso4762, the same, half a dot down      |
| 2    | 3      | din916, 1.5-dot thread lines              | din916, the same, half a dot down       |
| 2    | 4      | iso7379, 1.5-dot thread lines             | iso7379, the same, half a dot down      |
| 3    | 1      | iso7045, 2.0-dot thread lines             | iso7045, the same, half a dot down      |
| 3    | 2      | iso4762, 2.0-dot thread lines             | iso4762, the same, half a dot down      |
| 3    | 3      | din916, 2.0-dot thread lines              | din916, the same, half a dot down       |
| 3    | 4      | iso7379, 2.0-dot thread lines             | iso7379, the same, half a dot down      |
| 4    | 1      | slot, 27.1-dot head                       | slot, 38-dot head                       |
| 4    | 2      | cross, 27.1-dot head                      | cross, 38-dot head                      |
| 4    | 3      | hollow hexagon, 27.1-dot head             | hollow hexagon, 38-dot head             |
| 4    | 4      | six-lobe, 27.1-dot head                   | six-lobe, 38-dot head                   |
| 5    | 1      | slot, 27.1-dot head, full cross           | slot, 38-dot head, full cross           |
| 5    | 2      | cross, 27.1-dot head, full cross          | cross, 38-dot head, full cross          |
| 5    | 3      | hollow hexagon, 27.1-dot head, full cross | hollow hexagon, 38-dot head, full cross |
| 5    | 4      | six-lobe, 27.1-dot head, full cross       | six-lobe, 38-dot head, full cross       |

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

**Group 4 — the head-view marks alone.** Each cell is a bare head circle with its mark and
centre-line stubs, drawn by the same code as the catalog (`catalog/drive_marks.py`). Columns,
left to right: slot, cross, hollow hexagon, six-lobe. Top row: 27.1-dot head (the smallest
head, iso4762). Bottom row: 38-dot head (about the median head).

**Group 5 — the same marks with a full centre-line cross.** The same eight cells as group 4, in
the same places, with one difference: the centre lines run through the head as a full cross
(chain lines meeting at the centre), as ISO 6410-3 Table 1 draws them, instead of the stubs
outside the circle. The cross is drawn the way the catalog draws it on a drawing without
simplified views, with the same pen (1.5 dots) and the same overhang past the circle as the
stubs. A filled mark (slot, cross, six-lobe) paints over the centre lines, and the centre
lines paint over the hollow hexagon, in the same order as a served drawing. The shipped
drawings use the stubs because a full cross merged with the marks on screen
(`docs/superpowers/specs/2026-12-13-head-view-drive-marks.md`); this group checks that on paper.
On the 27.1-dot row the gaps of the chain are shorter than the pen's round ends, so the cross
prints as two continuous lines; a served drawing at that size would print the same, so judge it
as it prints.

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

**Group 4.** At 27.1 dots (top row) each mark must be told apart from the other three by its
shape alone, not by its place in the row. A mark that is confused with another fails; name
the pair. The bottom row (38 dots) shows whether a failure goes away on a larger head.

On the default label the hexagon marks print on heads of 27.1 to 37.6 dots and the six-lobe
marks on 27.1 to 29.6 dots. Slot heads print at 41.2 to 48.4 dots and cross heads at 44.4 to
47.1, so both rows are smaller than any real slot or cross head; group 1 shows those at
their real size. When you report a confused pair, name the sizes.

**Group 5.** Compare each mark in group 5 with the same mark in group 4: same column, same row.
For each mark ask one question: is it still recognisable as the same mark with the full cross
through it? Judge both rows, and the 27.1-dot row first. A mark passes when it reads the same
as its group 4 cell; it fails when the cross lines hide its shape or make it look like another
mark (name that mark). Report which marks pass and which fail, with the head size.

## What to send back

One line per question, for example:

```text
drawings: all 19 pass
thread pen: 2.0
marks: all four distinct at 27.1
full cross: all four pass at 27.1
```

or, when something fails:

```text
drawings: din6912 pocket prints as a black block; iso7047 lens lines lost
thread pen: none qualifies
marks: hexagon and six-lobe confused at 27.1, distinct at 38
full cross: slot and hexagon pass; cross and six-lobe fail at 27.1, pass at 38
```

Switching thread lines on (a thread pen passed by `build_catalog`) is a follow-up change that
starts from these lines. Marking families ready (`READY_THREADED_FAMILIES` in
`catalog/models/_registry.py`) also waits for the roadmap decision on the meaning of "follows
ISO 6410-3" (row 10 of `catalog/ISO6410-DEVIATIONS.md`); these results inform it but do not
make it.
