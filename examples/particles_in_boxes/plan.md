# Particles in boxes: why we divide by n_s!

- **Audience:** students meeting combinatorics for the first time (first-year undergraduate physics: counting microstates in statistical mechanics). Assumed prior knowledge: none in combinatorics. Factorials and the product symbol are introduced on screen.
- **Learning goal:** after watching, a student can explain (1) why n particles can be lined up in n! orders, (2) why every way of filling the boxes comes from exactly n_1! n_2! ... n_N! of those orderings (the same number for every way), and so (3) why W = n! / (n_1! n_2! ... n_N!) is a division, not a subtraction.
- **Misconceptions targeted:**
  - "Fix an over-count by subtracting the duplicates." The over-count is a *factor*: every way is counted the same number of times.
  - "Different ways might be over-counted by different amounts." The within-box shuffles depend only on how many particles a box holds, not on which.
  - "{A,B}|{C,D} and {C,D}|{A,B} are the same." The boxes are different states.
- **Scene file:** `examples/particles_in_boxes/particles_in_boxes.py`
- **Approach:** n! orderings, chop the line into blocks of widths n_1, n_2, ..., divide off the within-box degeneracy; worked example n = 3, n_1 = 2, n_2 = 1 with the six orderings in three coloured pairs, "÷2" over each.

## Terminology (matches the problem)
- **Configuration:** the numbers n_1, ..., n_N (how many particles each box holds).
- **Way (of realising it):** which particles sit in which box. W counts these.
- **Ordering:** all n particles in a line. There are n! of them.

## Visual hook
Three labelled particles and two boxes: box 1 holds two, box 2 holds one. Fill them; shuffle the two inside box 1 and nothing changes. Listing gives W = 3. Then: 20 particles, 10 per box, gives 184 756 ways, far too many to list. We need a way to count without listing.

## The explanation in one paragraph
Lining particles up is easy to count: n choices for the first place, n - 1 for the next, ..., so n! orderings. Turn any ordering into a way by cutting the line into blocks: the first n_1 go into box 1, the next n_2 into box 2, and so on. Every way arises like this, but many times over: the orderings that give a particular way are exactly the ones you get by shuffling the particles *within* each block, n_1! choices for block 1 times n_2! for block 2 and so on (independent choices multiply). That number only depends on the block sizes, never on which particles are in them, so every way is counted the same n_1! n_2! ... n_N! times. Arranged as a rectangle (one row per way, one column per shuffle pattern), the n! orderings fill W rows of equal length: n! = W x n_1! n_2! ... n_N!, so W = n! / prod n_s!. Dividing undoes a "counted k times each". Subtracting would need the number of extra copies, n! - W, which already needs the answer.

## Colour map
| Role | Colour | What it is in this lesson |
|---|---|---|
| INPUT | blue `#58C4DD` | particles (letters), orderings, n! |
| OUTPUT | green `#83C167` | ways (row tags, the collapsed results), W |
| INSIGHT | yellow `#FFFF00` | the degeneracy: within-box shuffle arrows, n_s!, column headers, "counted k times" |
| ERROR | coral `#FC6255` | the subtraction route (clip 4 aside): "24 - 18" needs W |
| AUXILIARY | lavender `#9A72AC` | box outlines, slot outlines, the cut lines (lines only) |
| TEXT / MUTED | white / grey | captions, box names, brackets |

## Maths to verify before animating
All checked by `verify.py` (itertools brute force + sympy, passes in ~6 s):
- n = 3, widths (2, 1): orderings ABC ACB BAC BCA CAB CBA; 3 x 2 x 1 = 3! = 6. Ways and their orderings: {A,B}|{C} <- ABC, BAC; {A,C}|{B} <- ACB, CAB; {B,C}|{A} <- BCA, CBA. Every way counted 2! x 1! = 2 times; W = 6 / 2 = 3, equal to a direct count.
- n = 4, widths (2, 2): 24 orderings, 6 ways, each counted 2! x 2! = 4 times, W = 24 / 4 = 6; extra copies 24 - 6 = 18. Rows: {A,B}|{C,D}, {A,C}|{B,D}, {A,D}|{B,C}, {B,C}|{A,D}, {B,D}|{A,C}, {C,D}|{A,B}. The rectangle (row = way, column = shuffle pattern) uses each of the 24 orderings exactly once, and every cell produces its row's way. {A,B}|{C,D} and {C,D}|{A,B} are both present (distinct ways).
- Hook: n = 20, widths (10, 10): W = 20! / (10! 10!) = 184 756.
- General: W = n! / prod n_s! and "every way counted prod n_s! times" both hold against brute force in all 329 cases with n <= 6, N <= 4, empty boxes included (0! = 1).
- On-screen numbers are computed in the scene with `math.factorial` / `math.comb`.

## Scenes (one Scene class per beat group)
Layout: full frame (the diagrams are wide), captions in a band below the diagram.

Each beat is one `with self.stage("<name>"):` block; its name is in brackets. **Pauses** lists the beat's pauses in the order they come, as the scene code has them (defaults in `utils/pacing.py`: `tick` 0.3 s, `register` 1 s, `read` timed by the text, `think` at least 4 s; `timing.json` can retune them). Every pause but a tick is one contact-sheet tile. Durations are on screen.

### 1. `FillTheBoxes` (47 s)
Title: "How many ways can we fill the boxes?"

| # | Beat | Animation | Pauses |
|---|---|---|---|
| 1 | (`set-up`) Two boxes (lavender), "box 1: n_1 = 2", "box 2: n_2 = 1"; three particles A, B, C (blue) above. Caption: the configuration n_1 = 2, n_2 = 1 | FadeIn, Write | read |
| 2 | (`one way`) A and B drop into box 1, C into box 2. "One way: A and B in box 1, C in box 2" | particles move in | register (after the drop), read |
| 3 | (`order in a box`) A and B swap places inside box 1. "Swap them: still the same way. Order inside a box doesn't matter." | Swap along arcs | register (after the swap), think |
| 4 | (`all the ways`) The first way shrinks to the left; the other two fade in beside it; every box turns green. "Box 2 holds just one particle: A, B or C." W = 3 (green) | move, FadeIn, Write | register (after the shrink), read |
| 5 | (`too many to list`) "20 particles, 10 per box: W = 184 756. Too many to list: we need to count without listing." | Write | think |

### 2. `LineUpThenCut` (78 s)
Title: "Line them up first"

| # | Beat | Animation | Pauses |
|---|---|---|---|
| 1 | (`slots`) Three empty slots. "Start with something easier to count: line-ups (orderings)." | Create | read |
| 2 | (`3 x 2 x 1`) Slot 1: A, B, C flicker through, count 3; slot 2: B, C, count 2; slot 3: C, count 1. "3 x 2 x 1 = 3! = 6"; "3! means 3 x 2 x 1" | cycling letters, Write | tick after each flick; register after each slot's count (x3); read |
| 3 | (`all six`) All six orderings listed | LaggedStart FadeIn | read |
| 4 | (`the cut`) The cut: dividers in the list, braces "box 1", "box 2", lavender boxes under the slots. "The first 2 in the line go into box 1, the last 1 into box 2." ABC: highlighted, copied into the slots, dropped into the boxes, copied as a way tag {A,B}\|{C} | Create, particles drop | read; register x3 (one per move); read |
| 5 | (`same way`) BAC drops in the same three moves: the same way. "Different ordering, same way: the line has an order; the boxes don't." Both tags flash. Question: "So how many orderings give each way?" | particles drop, Indicate | register x3; read; think |

### 3. `EachWayCountedTwice` (65 s)
Title: "How many orderings give each way?"
This is the coloured-pairs picture (the six orderings in three pairs), laid out as a rectangle: one row per way, so "every group is the same size" becomes "every row is the same length".

| # | Beat | Animation | Pauses |
|---|---|---|---|
| 1 | (`six orderings`) The six orderings (lexicographic), each cut into box 1 (2 places) and box 2 (1 place) | FadeIn | read |
| 2 | (`sort into rows`) Each ordering flies to the row of the way it gives; an arrow to its green way tag on the right: {A,B}\|{C}, {A,C}\|{B}, {B,C}\|{A}. Column headers (yellow): "alphabetical", "swap box 1" | LaggedStart moves | register (after the sort), read |
| 3 | (`within-box shuffle`) Yellow swap arrow over box 1 in each row: "box 1: 2! = 2 orders; box 2: 1! = 1" | Create arrows | read |
| 4 | (`every row the same`) "Every way is counted 2! x 1! = 2 times, whichever particles are in the boxes." A yellow outline round each row; 3! = W x 2! 1! | Create, Write | think |
| 5 | (`divide`) "÷2" on each row's arrow; each row collapses into its tag. The tags slide to the centre: W = 3; the equation becomes W = 3!/(2! 1!) = 6/2 = 3. "W = 6 ÷ 2 = 3: the same 3 ways we listed at the start." | rows merge into tags, TransformMatchingTex | read (after the collapse); register (after the slide); register (after the morph); think |

### 4. `TwoBoxesOfTwo` (73 s)
Title: "Two boxes, two shuffles"

| # | Beat | Animation | Pauses |
|---|---|---|---|
| 1 | (`24 orderings`) Four particles, box 1 and box 2 each hold 2. "4! = 24 orderings": all 24 fade in as a grid (lexicographic) | FadeIn | read |
| 2 | (`sort into rows`) Sort into the rectangle: 6 rows x 4 columns, each row with an arrow to its green way tag, headers (yellow) "alphabetical", "swap box 1", "swap box 2", "swap both" | LaggedStart moves | register (after the sort), read |
| 3 | (`two shuffles`) Swap arcs over row 1's shuffled pairs. "Box 1 can be ordered in 2! ways and, separately, box 2 in 2! ways: 2! x 2! = 4 orderings give each way." | Create, Write | read |
| 4 | (`same for every way`) "The column headers never name a particle, so every way is counted the same 4 times." The arcs fade as the headers flash; then a yellow outline round every row | FadeOut, Indicate, Create | think |
| 5 | (`boxes are states`) Tags {A,B}\|{C,D} and {C,D}\|{A,B} flash, then their rows are outlined in green: "different ways: the boxes are different states" | Indicate, Create | read |
| 6 | (`divide`) "4! = W x 2! 2!  =>  W = 24 ÷ 4 = 6"; "All 24 orderings = W rows of 4." | Write | read |
| 7 | (`why divide`) "Why ÷, not -? Subtracting needs the extra copies, 24 - 6 = 18 (coral), and that needs W. Dividing needs only the 4, from the box sizes." | Write | think |

### 5. `TheGeneralCount` (57 s)
Title: "Any number of boxes"

| # | Beat | Animation | Pauses |
|---|---|---|---|
| 1 | (`general line-up`) A long line of particles A B C D E F G H ... P_{n-1} P_n with braces n_1, n_2, n_3, ..., n_N underneath. "n particles in a line: n! orderings." | Create, Write | read |
| 2 | (`shuffles multiply`) A yellow shuffle arc over each block, labelled n_1!, n_2!, ...: "Each box's particles can be shuffled in n_s! ways, whatever the other boxes do, so every way is counted n_1! n_2! ... n_N! times." | Create, Write | read |
| 3 | (`n! = W x shuffles`) n! = W x n_1! n_2! ... n_N! | Write | read |
| 4 | (`divide`) W = n! / (n_1! n_2! ... n_N!) = n! prod_{s=1}^{N} 1/n_s!, with the product symbol spelled out | Write, FadeIn | think |
| 5 | (`checks`) Checks: 3! / (2! 1!) = 3, 4! / (2! 2!) = 6. "Empty box: 0! = 1, nothing to shuffle." | Write | think |

## As built
Scene file `particles_in_boxes.py`. Rows and columns of the rectangles come from the same enumeration as the verify script (`rectangle()` asserts that every ordering is used once and every cell gives its row's way); every number on screen comes from `math.factorial` / `math.comb`.

Every beat is a stage, named as in the beat tables; every hold is a pause kind (`utils/pacing.py`). `timing.json` retunes two steps: the cut lines draw 1.5x faster (`LineUpThenCut/the cut/2`), the boxes 1.5x slower (`LineUpThenCut/the cut/3`; the braces and box labels share that step, so they slow too).

Durations on screen: 47, 78, 65, 73, 57 s; 5 min 19 s in all. Contact-sheet tiles (one per pause, ticks excepted): 8, 16, 9, 8, 5.

Changes from the plan:
- Column headers are "alphabetical" (each box's particles in alphabetical order), "swap box 1", "swap box 2", "swap both". "As lined up" was wrong: every column is a line-up.
- Way tags sit on the right of each row, after an arrow ("this row of orderings gives this way"). The ÷2 sits on that arrow, and the row then slides along it into the tag.
- Clip 1: when the three ways are listed, the box outlines turn green (a way is a result W counts). Physical boxes are lavender; way pictures have green boxes throughout.
- Clip 2: each ordering's particles drop into the boxes and stay there during the hold; the resulting way is copied as a small tag next to that ordering in the list.
- Clip 4: rows {A,B}|{C,D} and {C,D}|{A,B} stay outlined in green while the "different states" caption is up.
- Clip 5: the checks use 3!/(2! 1!) inline rather than stacked fractions (readable at caption size).

## Known cosmetic issues
None open. Clip 4's way-tag letters are smaller than in clips 2 and 3 (fs 28 in 0.56 squares, 0.05 from the outline): its rows are 0.64 apart, so a bigger square doesn't fit.
