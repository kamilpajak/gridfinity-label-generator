# Batch A print test: how to print and judge the strips

Three tape strips decide on paper what a screen cannot show for the 19 driven-screw drawings
of roadmap batch A (`docs/superpowers/specs/2026-12-12-drawing-style-toggle-roadmap.md`):

| Strip | Question it answers                                                                             |
| ----- | ----------------------------------------------------------------------------------------------- |
| A     | Do the 19 drawings, as they would ship, read on a 12 mm label?                                  |
| B     | Are thread lines drawn, and with which pen (1.5 or 2.0 printed dots; 2.5 for reference)?        |
| C     | Can the four head-view drive marks be told apart at the smallest printed head (27.1 dots wide)? |

A "printed dot" is one pixel of the 360 dpi label printer, 0.0706 mm.

## Build the strips

Run both steps from the repository root:

```bash
./catalog/run python -m catalog.qa.print_test_batch_a   # in the container: SVG cells + index.json
node catalog/qa/build-print-test-batch-a.mjs            # on the host: one PNG per strip
```

The second step needs Playwright's Chromium (`pnpm exec playwright install chromium` once).
Everything lands in `catalog/out/print-test/batch-a/`, which git ignores:

- `strip-a-360dpi.png`, `strip-b-360dpi.png`, `strip-c-360dpi.png`: the strips to print.
- `strip-*-360dpi.html`: the page each strip was rendered from, to look at on screen.
- `index.json`: every cell of every strip with its drawing id and variant, in tape order.

The Node step prints a JSON report with each strip's size (`png_mm`). Today the strips are:

| Strip | Pixels     | Size on tape    |
| ----- | ---------- | --------------- |
| A     | 3772 x 142 | 266.1 x 10.0 mm |
| B     | 7522 x 142 | 530.7 x 10.0 mm |
| C     | 1509 x 142 | 106.5 x 10.0 mm |

## Print

Print each PNG at 100 % on 12 mm tape, the same way the pen-weight strip was printed (see
"Line style" at the top of `catalog/render.py`). The PNG is the printable area of the tape:
10 mm tall, 360 dpi stamped in the file, no white border. So:

- Place the image at its own size. Do not use "fit to tape" or any other scaling.
- Do not add a margin of your own; the printer adds the tape margin.
- Check the print with a ruler: each strip must be as long as its `png_mm` width, within
  about 1 mm, and each group bar 4 mm tall. A strip that is longer or shorter was scaled, and
  every dot on it is wrong; print it again.

Only the printed tape counts. The screen shows grey edges that the 1-bit printer cannot make.

## Read a strip

- Each group starts with solid vertical bars: one bar for group 1, two bars for group 2, and
  so on. Bars, not digits, because a digit that small is the very thing under test.
- After the bars come the cells of that group, left to right, in the order below. Each cell
  is one 11.4 x 10 mm image slot, the slot the app gives a drawing on a 35 mm label.
- In strips A and B a cell holds the head view (the circle on the left; the socket end on a
  set screw) and the side view (right).

**Strip A — the drawings as they would ship** (no thread lines):

| Bars | Family         | Cells, left to right                                            |
| ---- | -------------- | --------------------------------------------------------------- |
| 1    | slotted screws | din84, din85, din963, din964, iso7045, iso7046, iso7047         |
| 2    | socket screws  | iso4762, iso14579, din6912, din7984, iso14580, din7991, iso7380 |
| 3    | set screws     | din913, din914, din915, din916                                  |
| 4    | shoulder screw | iso7379                                                         |

The drive mark to expect: a slot band on din84, din85, din963 and din964; a cross (×) on
iso7045, iso7046 and iso7047; a six-lobe mark on iso14579 and iso14580; a hollow hexagon on
all the others.

**Strip B — thread lines.** Every group holds the same five drawings, left to right:
iso7045, iso4762, din7984, din916, iso7379. Each drawing is there twice, side by side: as
placed, then moved half a printed dot down. Which dot rows a thin line prints on depends on
where the line falls on the dot grid (its phase), and on a label that phase changes with the
label length, the QR code and the image's place. The two copies show the two extremes: the
same line can print one dot row thicker or thinner in one copy than in the other.

| Bars | Thread lines                           |
| ---- | -------------------------------------- |
| 1    | none (the drawings as they would ship) |
| 2    | 1.5 dots                               |
| 3    | 2.0 dots                               |
| 4    | 2.5 dots (the outline pen)             |

Thread lines are two lines inside the shank outline, parallel to the axis, along the
threaded length only (on iso7379 not on the plain shoulder). Each sits 4.5 printed dots in from
the outline, centre to centre (`THREAD_MIN_INSET_DOTS` in `catalog/render.py`; 3.97 on din916,
capped to clear the socket pocket), so about 2 to 2.5 dots of white remain between each
thread line and the outline. The half dot keeps a thread line off the outline's dot phase, so
a thin pen cannot print as thick as the outline merely because of where the drawing lands.

The 2.5-dot pen is the outline pen (`VISIBLE_DOTS`). ISO 6410-1 (clause 3.2.1) draws the
thread root line thin against a thick outline, so 2.5 is on the strip as the upper reference,
not as a candidate.

**Strip C — the head-view marks alone.** Each cell is a bare head circle with its mark and
centre-line stubs, drawn by the same code as the catalog (`catalog/drive_marks.py`).

| Bars | Head diameter on tape                  | Cells, left to right                  |
| ---- | -------------------------------------- | ------------------------------------- |
| 1    | 27.1 dots (the smallest head, iso4762) | slot, cross, hollow hexagon, six-lobe |
| 2    | 38 dots (about the median head)        | slot, cross, hollow hexagon, six-lobe |

## Decide

**Strip A.** For each of the 19 drawings check two things:

1. The drive mark is recognisable as the one it should be: slot, cross, hexagon or six-lobe.
2. The side view is readable:
   - a socket pocket shows as an outline with white inside, not as a black block;
   - on din916 the two cup-point lines at the point end are visible;
   - on iso7047 the cross lines inside the raised head (the lens) are visible.

A drawing that fails is listed with what failed.

**Strip B.** The candidate pen is the thinnest one at which, on all five drawings and in
both copies of each:

- both thread lines print as continuous lines, with no breaks, and
- each thread line stays separated by white from the outline (and, on din916, from the
  socket pocket), and
- each thread line reads visibly thinner than the outline.

A pen that passes in one copy only fails: the result depends on the phase, and a label can
print either one. If no pen qualifies, thread lines stay off and row 10 of
`catalog/ISO6410-DEVIATIONS.md` becomes permanent. A pen of 2.0 or more needs its own row in
that register: the thread line is then thicker than the thin pen of row 8 (1.5 dots). Group 1
is the reference: it shows the same drawings without thread lines.

**Strip C.** At 27.1 dots (group 1) each mark must be told apart from the other three by
its shape alone, not by its place in the row. A mark that is confused with another fails;
name the pair. Group 2 shows whether a failure goes away on a larger head.

On the default label the hexagon marks print on heads of 27.1 to 37.6 dots and the six-lobe
marks on 27.1 to 29.6 dots. Slot heads print at 41.2 to 48.4 dots and cross heads at 44.4 to
47.1, so both groups are smaller than any real slot or cross head; strip A shows those at
their real size. When you report a confused pair, name the sizes.

## What to send back

One line per strip, for example:

```text
A: all 19 pass
B: 2.0
C: all four distinct at 27.1
```

or, when something fails:

```text
A: din6912 pocket prints as a black block; iso7047 lens lines lost
B: none qualifies
C: hexagon and six-lobe confused at 27.1, distinct at 38
```

Switching thread lines on (a thread pen passed by `build_catalog`) is a follow-up change that
starts from these three lines. Marking families ready (`READY_THREADED_FAMILIES` in
`catalog/models/_registry.py`) also waits for the roadmap decision on the meaning of "follows
ISO 6410-3" (row 10 of `catalog/ISO6410-DEVIATIONS.md`); these results inform it but do not
make it.
