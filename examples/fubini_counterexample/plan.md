# Fubini counterexample: why the order of integration picks the sign

- **Audience:** strong first-year undergraduates, mathematical methods (an extension topic). Already knows the two iterated integrals (-pi/4, +pi/4) and the cut-off formula for I(eps, delta) (clip 3).
- **Learning goal:** after watching, the student can explain (1) why integrating dx first means the cut-off corner approaches the origin hugging the y-axis (and dy first, the x-axis), and (2) why hugging the y-axis gives -pi/4 and the x-axis +pi/4.
- **Misconceptions targeted:** "the order of integration is bookkeeping"; "a strip that gets thinner contributes less and less".
- **Scene file:** `examples/fubini_counterexample/fubini_counterexample.py`

## Visual hook
The integrand as a landscape on the unit square: a blue lobe (f > 0) below the diagonal, a coral lobe (f < 0) above it, both blazing up towards the corner (0, 0). Same square, same function, two answers. Then the answer is shown to be about *which way you walk into that corner*.

## The explanation in one paragraph
Cut out the corner: R(eps, delta) = [eps,1] x [delta,1]. On R everything is finite and Fubini holds. Integrating dx first sends eps -> 0 before delta -> 0, so the corner (eps, delta) slides to the y-axis and then down it; dy first does the mirror image. Why that fixes the sign: R splits into the symmetric square [m,1]^2 (m = max(eps, delta)), which integrates to exactly 0 because f(y,x) = -f(x,y), plus a leftover strip along whichever axis the corner is hugging. That strip lies entirely inside one lobe: coral along the y-axis, blue along the x-axis. The strip gets thinner but its integral does not shrink, because f ~ 1/r^2 exactly offsets the lost area (scaling by 1/delta maps it to [0,1] x [1, 1/delta], tending to the infinite strip with integral -pi/4). In the cut-off formula, the only order-dependent term tan^-1(delta/eps) *is* the angle phi of the corner, and the limit is pi/4 - phi.

## Colour map
| Role | Colour | What it is in this lesson |
|---|---|---|
| sign: f > 0 | blue `#58C4DD` (INPUT hex) | positive lobe (x > y), the x-axis path, the strip along the x-axis, +pi/4 |
| sign: f < 0 | coral `#FC6255` (ERROR hex) | negative lobe (y > x), the y-axis path, the strip along the y-axis, -pi/4 |
| AUXILIARY | lavender `#9A72AC` | cut-off boundary, corner guides (lines only) |
| INSIGHT | yellow `#FFFF00` | the angle phi, tan^-1(delta/eps) = phi, "pi/4 - phi" |
| TEXT / MUTED | white / grey | axes, eps and delta labels, symmetric-square outline, diagonal y = x |

**Lesson convention:** blue and coral mean the *sign of f* here, not input / error (like the basis-vector convention in linear algebra).

## Maths to verify before animating
All checked by `verify.py` (sympy + scipy, passes in ~4 s):
- f = d/dx(-x/(x^2+y^2)) = d/dy(y/(x^2+y^2)); f(y,x) = -f(x,y); f(lx, ly) = f/l^2; f = cos(2 theta)/r^2.
- Iterated integrals: dx inner -pi/4, dy inner +pi/4.
- I(eps, delta) = tan^-1(1/eps) - tan^-1(delta/eps) - pi/4 + tan^-1(delta), matches scipy at 4 corners.
- Limits: eps then delta -> -pi/4; delta then eps -> +pi/4; I(eps, eps) = 0 exactly (not just in the limit); along delta = t eps the limit is pi/4 - tan^-1(t) = pi/4 - phi.
- Symmetric square [m,1]^2 integrates to 0; for eps < delta, I equals the integral over the strip [eps,delta] x [delta,1] (and the mirror for delta < eps); f <= 0 on the y-axis strip, f >= 0 on the x-axis strip.
- Strip after eps -> 0: S(delta) = pi/4 - tan^-1(1/delta) -> -pi/4; equals the zoomed strip [0,1] x [1, 1/delta]; infinite strip [0,1] x [1, oo) gives -pi/4.
- On-screen numbers: I at corner (0, 0.35) = -0.449, (0.35, 0) = +0.449; S(delta) for delta = 0.5, 0.2, 0.1, 0.05, 0.01: -0.322, -0.588, -0.686, -0.735, -0.775.

## Scenes (one Scene class per beat group)
Layout for all: split. Unit-square diagram in LEFT_PANEL, formulas and live readouts in RIGHT_PANEL.

Each beat is one `with self.stage("<name>"):` block; its name is in brackets. **Pauses** lists the beat's pauses in the order they come, as the scene code has them (defaults in `utils/pacing.py`: `register` 1 s, `read` timed by the text, `think` at least 4 s; `none` marks a deliberate chain; `timing.json` can retune them). Every pause but `none` is one contact-sheet tile. Durations are on screen.

### 1. `TwoLobes` (59 s)
| # | Beat | Animation | Pauses |
|---|---|---|---|
| 1 | (`the landscape`) Title "Same square, two answers?". Unit square; heat map: blue below y = x, coral above, brightening towards (0,0); dashed diagonal, labelled y = x | Write title; Create box (axes and frame) with FadeIn heat map; Write labels; Create diagonal; FadeIn "y = x" | read |
| 2 | (`the function`) f(x,y) = (x^2 - y^2)/(x^2+y^2)^2 = cos 2theta / r^2; lobes labelled f > 0, f < 0 | Write, FadeIn | read |
| 3 | (`antisymmetry`) f(y,x) = -f(x,y): reflecting in y = x swaps the lobes | Write, curved arrow across the diagonal | read |
| 4 | (`two answers`) The two iterated integrals, inner integral in brackets: dx inner = -pi/4 (coral), then dy inner = +pi/4 (blue) | Write, one then the other | read; think |
| 5 | (`how`) "How? Near (0,0), \|f\| ~ 1/r^2, so iint \|f\| dA = oo: Fubini's theorem doesn't apply." (yellow) | Write | think |

### 2. `OrderPicksAPath` (85 s)
| # | Beat | Animation | Pauses |
|---|---|---|---|
| 1 | (`cut out the corner`) Title "Which way do we walk into the corner?". R bright, L-shaped corner dimmed, corner dot (eps, delta) = (0.35, 0.35). Right: I(eps, delta) as an iterated integral, each bound tied to its variable; "with the corner cut out, f is bounded, so here both orders give the same I"; live readout (0.000) | FadeIn, Write | read |
| 2 | (`dx inner`) "dx inner: every slice has y >= delta > 0, so it can run to x = 0: eps -> 0 first". A horizontal slice sweeps down and back; the corner slides left to the y-axis, leaving a coral trail; readout -> -0.449 | slice sweep, eps tracker | read; none (between the sweep's two legs); register; register |
| 3 | (`then dy outer`) "dy outer: then delta -> 0". Corner slides down the y-axis, coral trail; readout -> -0.785; "dx first: hugs the y-axis => -pi/4" | delta tracker, Write | read; register; read |
| 4 | (`dy inner`) Reset to (0.35, 0.35), caption "dy inner: every slice has x >= eps > 0, so it can run to y = 0: delta -> 0 first". A vertical slice sweeps; the corner slides down to the x-axis, blue trail; readout -> +0.449 | trackers, slice sweep | read; none; register; register |
| 5 | (`then dx outer`) "dx outer: then eps -> 0". Corner slides along the x-axis, blue trail; readout -> +0.785; "dy first: hugs the x-axis => +pi/4" | eps tracker, Write | read; register; read |
| 6 | (`both trails`) Both trails flash; caption (yellow): "the order of integration decides which axis the corner hugs" | Indicate, ReplacementTransform | think |

### 3. `TheAngleDecides` (72 s)
| # | Beat | Animation | Pauses |
|---|---|---|---|
| 1 | (`the formula`) Title "Where is the order hiding in the formula?". Right: the cut-off formula I = tan^-1(1/eps) - tan^-1(delta/eps) - pi/4 + tan^-1(delta) | Write | read |
| 2 | (`the corner's angle`) Left: ray from the origin to the corner, angle phi marked (yellow); in the formula, tan^-1(delta/eps) boxed: "= phi, the corner's angle" | Create ray and arc, SurroundingRectangle, Write | think |
| 3 | (`shrink along the ray`) Live I and phi; the corner shrinks to 0 along the ray (phi = 60 degrees); each term's limit, then I -> pi/2 - phi - pi/4 + 0 = pi/4 - phi | rho tracker, Write | read; register; think |
| 4 | (`every direction`) phi swept to 90, 45, 0 degrees at radius 0; after each, its case: -pi/4 (hugging the y-axis), 0 (the diagonal), +pi/4 (hugging the x-axis) | phi tracker, FadeIn, three times | register, read; register, read; register, think |

### 4. `CancellationLeavesAStrip` (51 s): why the sign
| # | Beat | Animation | Pauses |
|---|---|---|---|
| 1 | (`split the region`) Title "Why negative along the y-axis?". Corner near the y-axis, (eps, delta) = (0.06, 0.3). R = symmetric square [delta,1]^2 (white outline) + strip [eps,delta] x [delta,1] (coral outline) | Create outlines, Write | read |
| 2 | (`the square cancels`) The square's blue and coral halves shown; the blue half flips across y = x onto the coral half; "iint_square f dA = 0: reflect in y = x: same square, f -> -f" | FadeIn, Rotate a copy, Write | register; register; read |
| 3 | (`the strip`) The strip flashes; "I(eps, delta) = iint_strip f dA"; live readout; "strip lies above y = x, where f < 0: I < 0" | ShowPassingFlash, Write | think |
| 4 | (`mirror`) Corner moves near the x-axis: the strip runs along the x-axis, all blue: I > 0 | eps, delta trackers, ReplacementTransform | read |
| 5 | (`the diagonal`) eps = delta: no strip at all, I = 0 exactly | delta tracker, ReplacementTransform | think |

### 5. `TheStripThatWontVanish` (80 s): why exactly pi/4
| # | Beat | Animation | Pauses |
|---|---|---|---|
| 1 | (`the strip`) Title "Why doesn't the thin strip vanish?". eps = 0: strip [0,delta] x [delta,1]; readouts delta and S(delta) | Create, FadeIn | read |
| 2 | (`thinner strip`) delta shrinks 0.5 -> 0.05: the strip gets thinner, S grows -0.322 -> -0.735. "thinner strip, bigger integral?" above the square | delta tracker, Write | register; think |
| 3 | (`zoom in`) delta back to 0.5. Zoom panel in new coordinates u = x/delta, v = y/delta: the strip becomes 0 <= u <= 1, 1 <= v <= 1/delta; iint_strip f dA = int_{v=1}^{1/delta} int_{u=0}^{1} f(u,v) du dv, because f(delta u, delta v) = delta^-2 f(u,v) and dA = delta^2 du dv | delta tracker, FadeIn panel, Write | register; read; think |
| 4 | (`delta to 0`) delta -> 0.01: the zoomed strip runs off the top of the panel; delta -> 0: int_{v=1}^{oo} int_{u=0}^{1} f du dv = -pi/4. "Mirror image, the x-axis strip: +pi/4" | delta tracker, Write | register; read; think |

**Total:** 5 min 47 s on screen, 24 chapters in the joined video.

## As built
All five scenes in `fubini_counterexample.py`. Contact-sheet tiles (one per pause, `none` excepted), as of the publishing polish:
TwoLobes 6, OrderPicksAPath 14, TheAngleDecides 11, CancellationLeavesAStrip 7, TheStripThatWontVanish 9.

Changes from the plan, found in QA:
- Scene 2 ends with an INSIGHT caption, "the order of integration decides which axis the corner hugs", in the caption slot.
- Scene 3's phi label sits inside the arc and never past 20 degrees: at phi/2 it landed on the diagonal (phi = 90) and on the corner's guide line.
- Cut-off edges and guides fade as they reach an axis, and the trails draw above them; otherwise the trail along the y-axis was hidden under the lavender edge.
- Scene 5's zoom panel moved right, so the small square's "x" label doesn't read as the zoom panel's label.
- Readouts show 0.000 rather than +0.000 by hiding the sign glyph. Toggling `include_sign` changed the glyph count and crashed `FadeIn`.

Explicitness revision (the teacher's feedback on the first draft):
- Scene 1: the inner integral is shown with brackets; a closing line explains how the order can matter at all (|f| ~ 1/r^2, iint |f| = oo, so Fubini doesn't apply). One more held state (7).
- Scene 2: I(eps, delta) is written as an iterated integral with each bound tied to its variable, plus "with the corner cut out, f is bounded, so here both orders give the same I". The product-domain subscript is gone.
- Scene 3: each term's limit is stated first (tan^-1(1/eps) -> pi/2, tan^-1(delta) -> 0), then the sum, on two lines. A single underbraced line had to shrink too far to fit.
- Scene 5: the zoom uses new coordinates u = x/delta, v = y/delta. On screen: the strip's bounds before and after, iint_strip = int_{v=1}^{1/delta} int_{u=0}^{1} f du dv, why the deltas cancel, and the limit int_{v=1}^{oo} int_{u=0}^{1}. Zoom axes are labelled u, v, with a 1/delta marker at the strip's top. The question "thinner strip, bigger integral?" moved above the small square. One more held state (6).

Publishing polish:
- Pacing: every `wait()` replaced by stages and pause kinds (`register` after each move, `read` for new text, `think` for each result and the end of every clip). Beat names and pauses are in the scene tables above. The audit is clean for all five clips (layout, pacing, timing).
- Scene 1: the "y = x" label is white, not MUTED, and slightly larger. The "How?" line is split over three lines and the right column's spacing tightened, so the line is no longer shrunk to fit (23% larger than before).
- Scene 2: a register pause after each corner move and after each slice sweep; the sweep's two legs chain with `none`.
- Scene 3: the angle arc's radius grew from 0.9 to 1.1, so the phi label clears it (0.25 units, was 0.05). Wider spacing around the minus signs keeps the yellow box off them (0.19 and 0.23 units, was 0.11 and 0.15).
- Scene 4: the held state while the triangles fade in is now a deliberate register pause, and another follows the flip.
- `verify.py` re-run: all checks pass (no on-screen maths changed).
- Tuning (`timing.json`, each entry with its `why`):
  - Scene 1: the title and the dashed y = x line are written 25% faster; the box and heat map appear 50% more slowly. The opening is split in code into box, labels, then diagonal, so each has its own speed. (One `Create` over the whole decoration gave each of its 44 pieces an equal turn: the diagonal's 36 dashes took most of the step and the axis labels popped.)
  - Scene 2: the four text-writing steps (the title, the definition of I and the two "hugs the axis" lines) are 25% faster, and the four limit slides (eps -> 0 and delta -> 0, twice each) 1.5x faster.
  - Scene 3: the pauses after the formula and the angle line are 25% shorter, 3.9 s and 3.0 s. The second is deliberately below the usual 4 s minimum for a think pause.
- Finals (1080p60): `final/<Scene>.mp4` for each clip and `final/fubini_counterexample_1080p.mp4` (5 min 47 s, 24 chapters): TwoLobes 59 s, OrderPicksAPath 85 s, TheAngleDecides 72 s, CancellationLeavesAStrip 51 s, TheStripThatWontVanish 80 s. Audit clean.

## Known cosmetic issues
Fixed in the publishing polish: the faint "y = x" label (scene 1), the phi label on the arc and the box tight against the minus signs (scene 3), the unplanned held state (scene 4).

Accepted as they are:
- Scene 5: the zoom panel's heat map is nearly invisible above v = 1. f is small there, so only the strip outline reads. This is truthful: it is why the zoomed integral converges.
- Scene 5: the small square leaves empty space above it during beat 1, until "thinner strip, bigger integral?" appears there.

## Technical notes
- Heat map: one `ImageMobject` from a numpy RGBA array, colour by sign, alpha = 0.85(1 - e^(-|f|/3)) so the lobes read clearly and brighten towards the corner without saturating everywhere. Pinned exactly to the axes' (0,0) and (1,1) corners.
- Cut-off driven by `ValueTracker`s for eps and delta; region, dimmed L-shape, corner dot, guides and readout via `always_redraw`; readout uses `arctan2` so eps = 0 or delta = 0 is exact.
- eps / delta axis labels fade out as their value reaches 0 (otherwise they pile onto the origin and the 0 tick label).
- Scene 5 avoids a camera zoom (the audit assumes a fixed camera): the rescaled strip is drawn on its own small axes.
