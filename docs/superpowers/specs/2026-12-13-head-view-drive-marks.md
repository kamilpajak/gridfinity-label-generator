# Head-view drive marks for the simplified screw drawings

Decided 2026-12-13. Applies to the head view (the view down the screw axis) of every
generated screw drawing that follows ISO 6410-3:2021 Table 1 (simplified representation).

## Why the head view departs from Table 1

The people who use the label app look at the drive first: they need to tell a slot, a
cross recess, a hexagon socket and a hexalobular (Torx) socket apart at a glance on a
12 mm label. Table 1 draws a hexagon socket as a three-line star, which reads as Torx, and
it has no symbol for a hexalobular socket at all. So in the head view only, legibility
on the label wins over Table 1. Everything else (no hidden lines, no chamfers, no
screw-end shape, the side-view symbols) still follows Table 1.

The marks were checked on screen only, at ×6 enlargement and as 1-bit rasters in the
162 × 142 dot image slot. The mixed set has not been printed. A physical print test
decides before any screw family is marked ready.

## The marks

`D` is the head diameter. All sizes are fractions of `D` with a floor in printed dots;
the floor wins on small heads. "Solid" means a filled black shape with no outline.

| Drive                         | Mark                                                                             | Size                                                           |
| ----------------------------- | -------------------------------------------------------------------------------- | -------------------------------------------------------------- |
| Slot                          | Solid band at 45 degrees, running from rim to rim and cut off by the head circle | width `max(4.5 dots, 0.16 D)`                                  |
| Cross recess, type not stated | Solid ×: two bars crossing at the centre, turned 45 degrees                      | each bar `0.56 D` long, `max(4.0 dots, 0.16 D)` wide           |
| Hexagon socket                | Hollow hexagon outline, one corner up                                            | across corners `0.62 D`, drawn with the visible pen (2.5 dots) |
| Hexalobular socket (Torx)     | Solid six-lobe shape, one lobe up                                                | outer size `A = 0.70 D` (see below)                            |
| Phillips (type H)             | Solid upright four-wing star, wings tapering to the tips                         | designed, not used yet                                         |
| Pozidriv (type Z)             | Solid upright plus with four short 45-degree ticks between the arms              | designed, not used yet                                         |

The slot band rises to the right, the same direction as the 45-degree slot line drawn
today. The × is the cross of Table 1 rows 5, 7 and 9, drawn at recess width instead of
as two thin lines.

Hexalobular construction: outer radius `ra = 0.35 D`, inner radius `rb = 0.55 ra`, lobe
radius `rl = 0.24 ra`, lobe centres at `ra − rl` on the six lobe axes, each lobe joined to
the next by a concave arc tangent to both and passing at `rb` on the valley axis. The
flutes are deeper than ISO 10664, so the six lobes stay readable when printed small.

Phillips: wings reach `0.33 D` from the centre, tip half-width `0.04 D`, root `0.10 D`.
Pozidriv: plus `0.56 D` across, arm width `0.14 D`; ticks from `0.215 D` to `0.40 D` on the
diagonals, `max(2.4 dots, 0.07 D)` wide, at least 1.5 dots of white from the plus.

### Why the cross recess gets the neutral ×

Every cross-recess standard the app ships (11 of them) allows both type H (Phillips) and
type Z (Pozidriv), and the app has no field that says which one a label means. A Phillips
or Pozidriv mark would state something the label does not know. The two specific marks are
kept in this spec for a later feature: a per-label drive choice (not stated / PH / PZ).

## Centre lines in the head view

In the head view the centre lines are drawn only outside the head circle: four short
stubs that overhang the circle by the usual centre-line extension. A centre line running
through the head crossed the mark and turned the × and the slot into an eight-armed
asterisk on the label. The side view keeps its full centre line.

## Sizes on the default label

Head diameters of the 19 driven-screw drawings, in printed dots on the default label
(12 mm tape, 35 mm long, no QR code): min 27.1, median 37.6, max 48.5. At the median a
slot band is 6.0 dots wide and a cross bar 21 dots long.
