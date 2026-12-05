# Smoke test: where do the basis vectors go?

- **Audience:** 1st-year undergraduate (mathematical methods), first meeting matrices as transformations.
- **Learning goal:** a student can read off where a 2x2 matrix sends a vector, by reading its columns as the images of i-hat and j-hat.
- **Misconception targeted:** "a matrix is just a table of numbers" (no geometric meaning).
- **Scene file:** `calibration/smoke_test/smoke_test.py`
- **Purpose here:** calibration. Exercises LaTeX, colour roles, title zone, split screen, equation stack and the layout audit.

## Visual hook
A grid with two arrows on it. The whole grid moves, lines stay straight and evenly spaced, and the two arrows land somewhere new. Only then do the numbers appear: they were the landing spots all along.

## Colour map
| Role | Colour | What it is in this lesson |
|---|---|---|
| BASIS_I | green `#83C167` | i-hat, first column of A |
| BASIS_J | coral `#FC6255` | j-hat, second column of A (3B1B convention, not "error") |
| INPUT | blue `#58C4DD` | the grid being transformed (input space) |
| INSIGHT | yellow `#FFFF00` | the closing sentence |
| MUTED | grey | static background grid, title rule |

## Maths to verify before animating
A = [[1, -1], [1, 0]]. A(1,0) = (1,1), A(0,1) = (-1,0), det A = 1.
Moving grid spans [-2.5, 2.5]^2 (NumberPlane omits lines at the range ends, so this draws lines out to +/-2). A(x, y) = (x - y, x), so the image fits |x| <= 5, |y| <= 2.5; at 0.6 scene units per grid unit that is 3.0 x 1.5, inside LEFT_PANEL (half-width 3.0, half-height 3.2).

## Scene 1: `LinearTransformIntuition` (~23 s)
Layout: split. Grids and arrows in LEFT_PANEL, matrix and mappings in RIGHT_PANEL.

| # | Beat | Animation | Hold |
|---|---|---|---|
| 1 | Title "Where do the basis vectors go?" | Write title, Create rule | 0.5 |
| 2 | Faint fixed grid + blue grid appear | FadeIn, Create | 1 |
| 3 | i-hat (green) and j-hat (red) with labels | GrowArrow, Write | 1.5 |
| 4 | A = [[1, -1], [1, 0]], columns coloured green / red | Write | 1.5 |
| 5 | Apply A: grid and both arrows move together | ApplyMatrix + Transform, 3 s | 2 |
| 6 | i-hat -> (1, 1): first column copies out of A | TransformFromCopy | 1.5 |
| 7 | j-hat -> (-1, 0): second column copies out of A | TransformFromCopy | 1.5 |
| 8 | "Columns of A record where i-hat and j-hat land" (yellow) | Write | 2.5 |
