"""Particles in boxes: why W = n! / (n_1! n_2! ... n_N!) is a division.

Five clips, one Scene each:
  FillTheBoxes, LineUpThenCut, EachWayCountedTwice, TwoBoxesOfTwo, TheGeneralCount

Storyboard:   plan.md (in this folder)
Maths checks: verify.py
Every count on screen is computed here (math.factorial, math.comb, itertools), never typed in.
"""

from itertools import accumulate, permutations
from math import comb, factorial, prod

import numpy as np
from manim import (
    DOWN, LEFT, ORIGIN, PI, RIGHT, UP,
    Arrow, Brace, Circle, Create, CurvedDoubleArrow, FadeIn, FadeOut, GrowArrow, Indicate, LaggedStart,
    Line, MathTex, ReplacementTransform, RoundedRectangle, Square, SurroundingRectangle, Swap, Tex,
    TransformFromCopy, TransformMatchingTex, VGroup, Write,
)

from utils.layout import LessonScene, fit, make_title
from utils.palette import AUXILIARY, BACKGROUND, ERROR, INPUT, INSIGHT, OUTPUT, TEXT

# ---------------------------------------------------------------- counting (same rules as the verify script)


def cut(word, widths):
    """The box-filling rule: first n_1 of the line to box 1, next n_2 to box 2, ...
    Returns one alphabetically sorted string per box (a way)."""
    out, i = [], 0
    for w in widths:
        out.append("".join(sorted(word[i:i + w])))
        i += w
    return tuple(out)


def all_orderings(letters):
    return ["".join(p) for p in permutations(letters)]


def rectangle(letters, widths, patterns):
    """Rows = ways (sorted), columns = shuffle patterns (one permutation of positions per box)."""
    ways = sorted({cut(o, widths) for o in all_orderings(letters)})
    rows = [["".join(box[k] for box, perm in zip(way, pat) for k in perm) for pat in patterns] for way in ways]
    assert sorted(c for r in rows for c in r) == sorted(all_orderings(letters))   # each ordering exactly once
    assert all(cut(c, widths) == w for w, r in zip(ways, rows) for c in r)       # each row gives its own way
    return ways, rows


def degeneracy(widths):
    return prod(factorial(w) for w in widths)


# Columns of the rectangle. Headers name box positions only, never particles.
PATTERNS_21 = [((0, 1), (0,)), ((1, 0), (0,))]
HEADERS_21 = ["alphabetical", "swap box 1"]
PATTERNS_22 = [((0, 1), (0, 1)), ((1, 0), (0, 1)), ((0, 1), (1, 0)), ((1, 0), (1, 0))]
HEADERS_22 = ["alphabetical", "swap box 1", "swap box 2", "swap both"]

# ---------------------------------------------------------------- drawing helpers


def letter(ch, fs=40, color=INPUT):
    """A particle's name. Upright capitals; MathTex for subscripted names like P_n."""
    if "_" in ch:
        return MathTex(r"\mathrm{" + ch[0] + "}" + ch[1:], font_size=fs, color=color)
    return Tex(ch, font_size=fs, color=color)


def particle(ch, r=0.3, fs=40):
    disc = Circle(radius=r, stroke_color=INPUT, stroke_width=3, fill_color=BACKGROUND, fill_opacity=1)
    return VGroup(disc, letter(ch, fs).move_to(disc))


def box(side, color=AUXILIARY, width=4):
    return RoundedRectangle(corner_radius=0.07 * side, width=side, height=side, stroke_color=color, stroke_width=width)


# Where particles sit inside a square box, as fractions of its side: unordered, so not in a line.
SPOTS = {1: [(0, 0)], 2: [(-0.23, 0.2), (0.23, -0.2)]}


class LineUp(VGroup):
    """An ordering: letters in a line, with a lavender divider at each cut between boxes."""

    def __init__(self, word, widths, fs=40, gap=0.42, cut_gap=0.24):
        super().__init__()
        cuts = set(accumulate(widths[:-1]))
        xs, x = [], 0.0
        for i in range(len(word)):
            if i in cuts:
                x += cut_gap
            xs.append(x)
            x += gap
        self.letters = VGroup(*[letter(ch, fs).move_to([xi, 0, 0]) for ch, xi in zip(word, xs)])
        h = 0.55 * fs / 40
        self.divs = VGroup(*[Line(UP * h / 2, DOWN * h / 2, color=AUXILIARY, stroke_width=3)
                             .move_to([(xs[i - 1] + xs[i]) / 2, 0, 0]) for i in sorted(cuts)])
        self.add(self.letters, self.divs)
        self.word = word
        self.move_to(ORIGIN)


def tag_spots(side, letters):
    """Where the letters sit in a way tag's box: one in the middle; two staggered (unordered), with
    the same gap between them as between each letter and the box wall, so none crowds the outline."""
    if len(letters) == 1:
        return [(0.0, 0.0)]
    w = max(m.width for m in letters)
    h = max(m.height for m in letters)
    dx = (side / 2 + w / 2) / 3          # gap between the letters = gap to the side walls = (side - 2w) / 3
    dy = dx + (w - h) / 2                # the same gap to the top and bottom walls
    return [(-dx, dy), (dx, -dy)]


class WayPic(VGroup):
    """A way: boxes (green outline = a result we count) with their particles inside, unordered."""

    def __init__(self, way, side=0.75, fs=34, gap=0.15, color=OUTPUT):
        super().__init__()
        self.boxes = VGroup(*[box(side, color, 3) for _ in way]).arrange(RIGHT, buff=gap)
        self.letters = VGroup()
        self.letter_of = {}
        for b, contents in zip(self.boxes, way):
            ms = [letter(ch, fs) for ch in contents]
            for ch, m, (dx, dy) in zip(contents, ms, tag_spots(side, ms)):
                m.move_to(b.get_center() + np.array([dx, dy, 0]))
                self.letters.add(m)
                self.letter_of[ch] = m
        self.add(self.boxes, self.letters)


def phys_way(way, side=1.8, gap=0.8, r=0.3):
    """Big lavender boxes with particle discs, as in clip 1."""
    g = VGroup()
    g.boxes = VGroup(box(side), box(side)).arrange(RIGHT, buff=gap)
    g.parts = VGroup()
    for b, contents in zip(g.boxes, way):
        for ch, (dx, dy) in zip(contents, SPOTS[len(contents)]):
            g.parts.add(particle(ch, r).move_to(b.get_center() + side * np.array([dx, dy, 0])))
    g.add(g.boxes, g.parts)
    return g


def color_frac(frac, num, den, bar=TEXT):
    """Colour a \\frac mobject by glyph position: above the bar -> num, below -> den."""
    glyphs = frac.family_members_with_points()
    bar_m = max(glyphs, key=lambda g: g.width - 4 * g.height)
    y = bar_m.get_center()[1]
    for g in glyphs:
        g.set_color(bar if g is bar_m else num if g.get_center()[1] > y else den)
    return frac


def swap_arc(a, b, color=INSIGHT):
    """Curved double arrow over two letters: 'these two can trade places'."""
    lift = 0.1 * UP
    return CurvedDoubleArrow(a.get_top() + lift, b.get_top() + lift, angle=-2.2, color=color,
                             stroke_width=3, tip_length=0.12)


def row_arrow(x0, x1, y):
    return Arrow([x0, y, 0], [x1, y, 0], buff=0, color=TEXT, stroke_width=3,
                 max_tip_length_to_length_ratio=0.2)


def thin(n):
    """184756 -> 184\\,756 for LaTeX."""
    return f"{n:,}".replace(",", r"\,")


class Lesson(LessonScene):
    """LessonScene with a caption band: say() swaps the caption, top-aligned at cap_top."""

    cap_top = -2.3
    cap_fs = 32

    def caption(self, *parts, color=TEXT, fs=None):
        cap = Tex(*parts, font_size=fs or self.cap_fs, color=color)
        fit(cap, max_width=12.8)
        cap.move_to([0, self.cap_top - cap.height / 2, 0])
        return cap

    def say(self, *parts, color=TEXT, fs=None, run_time=0.7):
        new = self.caption(*parts, color=color, fs=fs)
        old = getattr(self, "_cap", None)
        anims = [FadeIn(new, shift=0.15 * UP)] + ([FadeOut(old)] if old is not None else [])
        self.play(*anims, run_time=run_time)
        self._cap = new
        return new


# ---------------------------------------------------------------- clip 1


class FillTheBoxes(Lesson):
    cap_top = -1.75

    def construct(self):
        title = make_title("How many ways can we fill the boxes?")
        side, gap, y = 1.8, 0.8, 0.15
        b1 = box(side).move_to([-(side + gap) / 2, y, 0])
        b2 = box(side).move_to([(side + gap) / 2, y, 0])
        lab1 = Tex(r"box 1: $n_1 = 2$", font_size=34).next_to(b1, DOWN, buff=0.2)
        lab2 = Tex(r"box 2: $n_2 = 1$", font_size=34).next_to(b2, DOWN, buff=0.2)
        P = {ch: particle(ch).move_to([x, 2.05, 0]) for ch, x in zip("ABC", (-1.1, 0, 1.1))}

        with self.stage("set-up"):
            self.play(FadeIn(title))
            self.play(Create(b1), Create(b2), FadeIn(lab1), FadeIn(lab2),
                      LaggedStart(*[FadeIn(p, shift=0.2 * DOWN) for p in P.values()], lag_ratio=0.2))
            self.say(r"3 particles, 2 boxes. The configuration: 2 particles in box 1, 1 in box 2.")
            self.pause("read")

        with self.stage("one way"):
            spot = lambda b, k: b.get_center() + side * np.array([*SPOTS[2][k], 0])
            self.play(P["A"].animate.move_to(spot(b1, 0)), P["B"].animate.move_to(spot(b1, 1)),
                      P["C"].animate.move_to(b2.get_center()), run_time=1.5)
            self.pause("register")
            self.say("One way: A and B in box 1, C in box 2.")
            self.pause("read")

        with self.stage("order in a box"):
            self.play(Swap(P["A"], P["B"]), run_time=1.2)
            self.pause("register")
            self.say(r"Swap A and B inside box 1: it's still the same way.\\"
                     r"The order inside a box doesn't matter.")
            self.pause("think")

        with self.stage("all the ways"):
            k, yw, xs = 0.7, 0.55, (-4.3, 0, 4.3)
            first = VGroup(b1, b2, *P.values())
            self.play(FadeOut(lab1), FadeOut(lab2), first.animate.scale(k).move_to([xs[0], yw, 0]), run_time=1.2)
            self.pause("register")
            ways = sorted({cut(o, (2, 1)) for o in all_orderings("ABC")})
            others = [phys_way(w, side, gap).scale(k).move_to([x, yw, 0]) for w, x in zip(ways[1:], xs[1:])]
            self.say(r"Box 2 holds just one particle: A, B or C. The other two go in box 1.")
            self.play(LaggedStart(*[FadeIn(o) for o in others], lag_ratio=0.4))
            all_boxes = [b1, b2] + [b for o in others for b in o.boxes]
            W = MathTex("W", "=", str(len(ways)), font_size=56, color=OUTPUT).move_to([0, -0.95, 0])
            self.play(*[b.animate.set_stroke(OUTPUT) for b in all_boxes], Write(W))
            self.pause("read")

        with self.stage("too many to list"):
            self.say(r"Even 20 particles, 10 in each box, give ", rf"$W = {thin(comb(20, 10))}$", r" ways.\\"
                     r"Far too many to list: we need a way to count them without listing.")
            self._cap[1].set_color(OUTPUT)
            self.pause("think")


# ---------------------------------------------------------------- clip 2


LIST_X = 1.3
LIST_Y = (2.2, 1.5, 0.8, 0.1, -0.6, -1.3)


class LineUpThenCut(Lesson):
    cap_top = -2.05

    def construct(self):
        title = make_title("Line them up first")
        SX, SY = (-4.6, -3.5, -2.4), 1.75
        slots = VGroup(*[Square(0.85, stroke_color=AUXILIARY, stroke_width=3).move_to([x, SY, 0]) for x in SX])

        with self.stage("slots"):
            self.play(FadeIn(title), Create(slots))
            self.say(r"Start with something easier to count: line-ups (orderings).")
            self.pause("read")

        with self.stage("3 x 2 x 1"):
            self.say(r"1st place: any of the 3 particles. 2nd place: any of the 2 left.\\3rd place: the 1 left.")
            chosen, nums = [], []
            for i, pool in enumerate(["ABC", "BC", "C"]):
                cur = None
                for ch in pool + (pool[0] if len(pool) > 1 else ""):   # flick through the candidates, keep the first
                    p = particle(ch).move_to(slots[i])
                    self.play(FadeIn(p) if cur is None else ReplacementTransform(cur, p), run_time=0.3)
                    self.pause("tick")
                    cur = p
                chosen.append(cur)
                n = MathTex(str(len(pool)), color=INPUT, font_size=46).move_to([SX[i], 0.85, 0])
                self.play(Write(n), run_time=0.4)
                self.pause("register")                                    # a beat between one slot and the next
                nums.append(n)
            times = [MathTex(r"\times", font_size=46).move_to([(SX[i] + SX[i + 1]) / 2, 0.85, 0]) for i in range(2)]
            rest = MathTex("=", "3!", "=", str(factorial(3)), font_size=46).next_to(nums[2], RIGHT, buff=0.25)
            rest[1].set_color(INPUT)
            rest[3].set_color(INPUT)
            self.play(*[Write(t) for t in times], Write(rest))
            self.say(r"$3!$, ``3 factorial'', means $3 \times 2 \times 1$.")
            self.pause("read")

        with self.stage("all six"):
            lst = [LineUp(w, (2, 1)).move_to([LIST_X, y, 0]) for w, y in zip(all_orderings("ABC"), LIST_Y)]
            self.play(LaggedStart(*[FadeIn(o.letters, shift=0.2 * LEFT) for o in lst], lag_ratio=0.15))
            self.say(rf"All ${factorial(3)}$ orderings.")
            self.pause("read")

        def drop(o, row_y):
            """Line-up -> slots -> boxes -> way tag: three moves, each followed by a register pause."""
            hl = SurroundingRectangle(o.letters, color=INPUT, buff=(0.12, 0.08), corner_radius=0.08)
            ps = [particle(ch, r=0.27).move_to(slots[i]) for i, ch in enumerate(o.word)]
            for p in ps:
                p[1].set_z_index(1)     # FadeIn adds the discs last, on top: keep the arriving letters above them
            self.play(Create(hl), *[TransformFromCopy(o.letters[i], ps[i][1]) for i in range(3)],
                      *[FadeIn(ps[i][0]) for i in range(3)], run_time=1.0)
            self.pause("register")
            s = 0.27
            self.play(ps[0].animate.move_to(B1.get_center() + [-s, s, 0]),
                      ps[1].animate.move_to(B1.get_center() + [s, -s, 0]),
                      ps[2].animate.move_to(B2.get_center()), run_time=1.0)
            self.pause("register")
            wp = WayPic(cut(o.word, (2, 1))).move_to([4.2, row_y, 0])
            arr = row_arrow(2.35, 3.2, row_y)
            self.play(GrowArrow(arr), TransformFromCopy(VGroup(B1, B2), wp.boxes),
                      *[TransformFromCopy(ps[i][1], wp.letter_of[o.word[i]]) for i in range(3)],
                      FadeOut(hl), run_time=1.2)
            self.pause("register")
            return wp, VGroup(*ps)      # particles stay in the boxes through the hold

        with self.stage("the cut"):
            self.play(FadeOut(VGroup(*nums, *times, rest, *chosen)))
            cut_line = Line(UP * 0.6, DOWN * 0.6, color=AUXILIARY, stroke_width=4).move_to([(SX[1] + SX[2]) / 2, SY, 0])
            br1 = Brace(VGroup(slots[0], slots[1]), DOWN, buff=0.12)
            br2 = Brace(slots[2], DOWN, buff=0.12)
            bl1 = Tex("box 1", font_size=32).next_to(br1, DOWN, buff=0.1)
            bl2 = Tex("box 2", font_size=32).next_to(br2, DOWN, buff=0.1)
            B1 = box(1.3).move_to([(SX[0] + SX[1]) / 2, -0.85, 0])
            B2 = box(1.3).move_to([SX[2], -0.85, 0])
            self.play(Create(cut_line), *[Create(o.divs) for o in lst])
            self.play(FadeIn(br1), FadeIn(br2), FadeIn(bl1), FadeIn(bl2), Create(B1), Create(B2))
            self.say(r"The cut: the first 2 in the line go into box 1, the last 1 into box 2.")
            self.pause("read")
            wp1, ps1 = drop(lst[0], LIST_Y[0])
            self.say(r"ABC: A and B land in box 1, C in box 2.")
            self.pause("read")

        with self.stage("same way"):
            self.play(FadeOut(ps1), run_time=0.5)
            wp2, _ = drop(lst[2], LIST_Y[2])
            self.say(r"BAC: different ordering, same way. The line has an order; the boxes don't.")
            self.play(Indicate(wp1, color=OUTPUT), Indicate(wp2, color=OUTPUT))
            self.pause("read")
            self.say(r"So how many orderings give each way?", color=INSIGHT, fs=36)
            self.pause("think")


# ---------------------------------------------------------------- clip 3


class EachWayCountedTwice(Lesson):
    cap_top = -2.45

    def construct(self):
        title = make_title("How many orderings give each way?")
        widths = (2, 1)
        ways, rows = rectangle("ABC", widths, PATTERNS_21)
        mob = {w: LineUp(w, widths).move_to([LIST_X, y, 0]) for w, y in zip(all_orderings("ABC"), LIST_Y)}

        with self.stage("six orderings"):
            self.play(FadeIn(title), *[FadeIn(m) for m in mob.values()])
            self.say(r"The ${}$ orderings, each cut into box 1 and box 2.".format(factorial(3)))
            self.pause("read")

        with self.stage("sort into rows"):
            CX, RY, HY, TX = (-3.7, -1.3), (1.3, 0.3, -0.7), 2.25, 2.0
            self.play(LaggedStart(*[mob[c].animate.move_to([CX[j], RY[i], 0])
                                    for i, r in enumerate(rows) for j, c in enumerate(r)], lag_ratio=0.12),
                      run_time=2.5)
            self.pause("register")
            arrows = [row_arrow(-0.35, 0.95, y) for y in RY]
            tags = [WayPic(w).move_to([TX, y, 0]) for w, y in zip(ways, RY)]
            heads = [Tex(h, font_size=30, color=INSIGHT).move_to([x, HY, 0]) for h, x in zip(HEADERS_21, CX)]
            self.play(*[GrowArrow(a) for a in arrows], *[FadeIn(t) for t in tags])
            self.play(*[FadeIn(h) for h in heads])
            self.say(r"Sort them by the way they give: one row per way.")
            self.pause("read")

        with self.stage("within-box shuffle"):
            arcs = [swap_arc(mob[r[1]].letters[0], mob[r[1]].letters[1]) for r in rows]
            self.play(*[Create(a) for a in arcs])
            self.say(r"Box 1 holds 2 particles: they can come in $2! = 2$ orders.\\"
                     r"Box 2 holds 1: $1! = 1$ order.")
            self.pause("read")

        with self.stage("every row the same"):
            rects = [SurroundingRectangle(VGroup(mob[r[0]], mob[r[1]], arcs[i]), color=INSIGHT, buff=(0.12, 0.06),
                                          corner_radius=0.1) for i, r in enumerate(rows)]
            self.say(r"Every way is counted $2! \times 1! = 2$ times, whichever particles are in the boxes:\\"
                     r"all $3!$ orderings $=$ $W$ rows of $2!\,1!$.")
            self.play(LaggedStart(*[Create(r) for r in rects], lag_ratio=0.3))
            eq1 = MathTex("3!", "=", "W", r"\times", r"2!\,1!", font_size=46).move_to([0, -1.6, 0])
            eq1[0].set_color(INPUT)
            eq1[2].set_color(OUTPUT)
            eq1[4].set_color(INSIGHT)
            self.play(Write(eq1))
            self.pause("think")             # the key relation: orderings = ways x shuffles

        with self.stage("divide"):
            self.play(FadeOut(VGroup(*rects)))
            divs = [MathTex(r"\div", str(degeneracy(widths)), color=INSIGHT, font_size=38).next_to(a, UP, buff=0.12)
                    for a in arrows]
            self.play(*[Write(d) for d in divs])
            self.say(r"Each row of 2 orderings is just 1 way: divide by 2.")
            self.play(*[FadeOut(VGroup(*[mob[c] for c in r]), target_position=tags[i].get_center(), scale=0.3)
                        for i, r in enumerate(rows)], FadeOut(VGroup(*arcs)), run_time=1.6)
            self.pause("read")              # the collapse is the division: time to see it and read why
            self.play(FadeOut(VGroup(*heads, *arrows, *divs)))
            tag_col = VGroup(*tags)
            brace = Brace(tag_col, RIGHT, buff=0.2)
            Wl = MathTex("W", "=", str(len(ways)), color=OUTPUT, font_size=46).next_to(brace, RIGHT, buff=0.15)
            res = VGroup(tag_col, brace, Wl)
            self.play(res.animate.shift((-res.get_center()[0]) * RIGHT + 0.3 * UP))
            self.pause("register")
            self.play(FadeIn(brace), Write(Wl))
            eq2 = MathTex("W", "=", r"\frac{3!}{2!\,1!}", "=",
                          r"\frac{" + str(factorial(3)) + "}{" + str(degeneracy(widths)) + "}", "=",
                          str(factorial(3) // degeneracy(widths)), font_size=46).move_to([0, -1.6, 0])
            eq2[0].set_color(OUTPUT)
            eq2[6].set_color(OUTPUT)
            color_frac(eq2[2], INPUT, INSIGHT)
            color_frac(eq2[4], INPUT, INSIGHT)
            self.play(TransformMatchingTex(eq1, eq2))
            self.pause("register")
            self.say(r"$W = 6 \div 2 = 3$: the same 3 ways we listed at the start.")
            self.pause("think")


# ---------------------------------------------------------------- clip 4


class TwoBoxesOfTwo(Lesson):
    cap_top = -2.62
    cap_fs = 30

    def construct(self):
        title = make_title("Two boxes, two shuffles")
        widths = (2, 2)
        n, deg = 4, degeneracy(widths)
        ways, rows = rectangle("ABCD", widths, PATTERNS_22)
        CX = (-4.25, -2.3, -0.35, 1.6)
        RY = tuple(1.75 - 0.64 * i for i in range(6))
        HY, TX = 2.52, 4.45                 # headers clear of row 1's swap arcs
        lex = all_orderings("ABCD")
        mob = {w: LineUp(w, widths, fs=34, gap=0.36, cut_gap=0.2).move_to([CX[k % 4], RY[k // 4], 0])
               for k, w in enumerate(lex)}

        with self.stage("24 orderings"):
            self.play(FadeIn(title))
            self.say(r"4 particles; box 1 holds 2, box 2 holds 2.\\"
                     rf"Line-ups: $4 \times 3 \times 2 \times 1 = 4! = {factorial(n)}$ orderings.")
            self.play(LaggedStart(*[FadeIn(mob[w]) for w in lex], lag_ratio=0.04), run_time=2)
            self.pause("read")

        with self.stage("sort into rows"):
            self.play(LaggedStart(*[mob[c].animate.move_to([CX[j], RY[i], 0])
                                    for i, r in enumerate(rows) for j, c in enumerate(r)], lag_ratio=0.04),
                      run_time=3)
            self.pause("register")
            arrows = [row_arrow(2.55, 3.35, y) for y in RY]
            tags = [WayPic(w, side=0.56, fs=28, gap=0.12).move_to([TX, y, 0]) for w, y in zip(ways, RY)]
            heads = [Tex(h, font_size=28, color=INSIGHT).move_to([x, HY, 0]) for h, x in zip(HEADERS_22, CX)]
            self.play(*[GrowArrow(a) for a in arrows], *[FadeIn(t) for t in tags])
            self.play(*[FadeIn(h) for h in heads])
            self.say(r"Sort them by the way they give: one row per way.")
            self.pause("read")

        with self.stage("two shuffles"):
            r0 = [mob[c].letters for c in rows[0]]
            arcs = [swap_arc(r0[1][0], r0[1][1]), swap_arc(r0[2][2], r0[2][3]),
                    swap_arc(r0[3][0], r0[3][1]), swap_arc(r0[3][2], r0[3][3])]
            self.play(*[Create(a) for a in arcs])
            self.say(r"Box 1 can be ordered in $2!$ ways and, separately, box 2 in $2!$ ways:\\"
                     rf"$2! \times 2! = {deg}$ orderings give each way.")
            self.pause("read")

        with self.stage("same for every way"):
            self.say(r"The column headers never name a particle,\\"
                     rf"so every way is counted the same ${deg}$ times.")
            # The arcs gave row 1's shuffles; the headers now carry them for every row. Fading the arcs
            # also keeps them out of the row outlines below, which they would cross.
            self.play(FadeOut(VGroup(*arcs)), LaggedStart(*[Indicate(h, color=INSIGHT) for h in heads], lag_ratio=0.2))
            rects = [SurroundingRectangle(VGroup(*[mob[c] for c in r]), color=INSIGHT, buff=(0.08, 0.04),
                                          corner_radius=0.08) for r in rows]
            self.play(LaggedStart(*[Create(r) for r in rects], lag_ratio=0.15))
            self.pause("think")             # the key claim: the same 4 for every way
            self.play(FadeOut(VGroup(*rects)))

        with self.stage("boxes are states"):
            self.say(r"A, B in box 1 and A, B in box 2 are different ways:\\the boxes are different states.")
            pair = [SurroundingRectangle(VGroup(tags[i], mob[rows[i][0]]), color=OUTPUT, buff=0.06, corner_radius=0.08)
                    for i in (0, -1)]
            self.play(Indicate(tags[0], color=OUTPUT, scale_factor=1.25),
                      Indicate(tags[-1], color=OUTPUT, scale_factor=1.25), run_time=1.5)
            self.play(*[Create(p) for p in pair])
            self.pause("read")
            self.play(FadeOut(VGroup(*pair)))

        with self.stage("divide"):
            eq = MathTex("4!", "=", "W", r"\times", r"2!\,2!", r"\quad\Longrightarrow\quad",
                         "W", "=", str(factorial(n)), r"\div", str(deg), "=", str(factorial(n) // deg),
                         font_size=42).move_to([0, -2.22, 0])
            for i in (0, 8):
                eq[i].set_color(INPUT)
            for i in (2, 6, 12):
                eq[i].set_color(OUTPUT)
            for i in (4, 10):
                eq[i].set_color(INSIGHT)
            self.say(rf"All ${factorial(n)}$ orderings $=$ $W$ rows of ${deg}$.")
            self.play(Write(eq[:5]))
            self.play(Write(eq[5:]))
            self.pause("read")

        with self.stage("why divide"):
            W = factorial(n) // deg
            self.say(r"Why $\div$, not $-$? Subtracting needs the extra copies, ",
                     rf"${factorial(n)} - {W} = {factorial(n) - W}$", r",\\",
                     rf"and that needs $W$. Dividing needs only the ${deg}$, from the box sizes.")
            self._cap[1].set_color(ERROR)
            self.pause("think")


# ---------------------------------------------------------------- clip 5


class TheGeneralCount(Lesson):
    cap_top = -2.55
    cap_fs = 30

    def construct(self):
        title = make_title("Any number of boxes")
        blocks_tok = [["A", "B", "C"], ["D", "E"], ["F", "G", "H"], None, ["P_{n-1}", "P_n"]]
        names = ["n_1", "n_2", "n_3", "n_N"]
        items = []
        for tok in blocks_tok:
            if tok is None:
                items.append(MathTex(r"\cdots", font_size=44))
            else:
                items.append(VGroup(*[letter(t, 44) for t in tok]).arrange(RIGHT, buff=0.32, aligned_edge=UP))
        line = VGroup(*items).arrange(RIGHT, buff=0.6, aligned_edge=UP).move_to([0, 1.3, 0])
        items[3].align_to(items[0][0], DOWN).shift(0.08 * UP)            # dots on the letters' mid-line
        divs = VGroup(*[Line(UP * 0.3, DOWN * 0.3, color=AUXILIARY, stroke_width=3)
                        .move_to([(items[i].get_right()[0] + items[i + 1].get_left()[0]) / 2,
                                  items[0][0].get_center()[1], 0]) for i in range(4)])
        blocks = [m for m in items if isinstance(m, VGroup)]
        braces = [Brace(b, DOWN, buff=0.15) for b in blocks]
        low = min(br.get_center()[1] for br in braces)
        for br in braces:
            br.shift((low - br.get_center()[1]) * UP)
        blabs = [MathTex(nm, font_size=38).next_to(br, DOWN, buff=0.1) for nm, br in zip(names, braces)]

        with self.stage("general line-up"):
            self.play(FadeIn(title))
            self.play(LaggedStart(*[FadeIn(m) for m in items], lag_ratio=0.15), Create(divs))
            self.play(*[FadeIn(b) for b in braces], *[Write(l) for l in blabs])
            self.say(r"$n$ particles in a line: $n!$ orderings.\\"
                     r"Box 1 gets the first $n_1$, box 2 the next $n_2$, and so on up to box $N$.")
            self.pause("read")

        with self.stage("shuffles multiply"):
            arcs = [swap_arc(b[0], b[-1]) for b in blocks]
            alabs = [MathTex(nm + "!", font_size=36, color=INSIGHT).next_to(a, UP, buff=0.06)
                     for nm, a in zip(names, arcs)]
            self.play(*[Create(a) for a in arcs], *[Write(l) for l in alabs])
            self.say(r"Each box's particles can be shuffled in $n_s!$ ways, whatever the other boxes do,\\"
                     r"so every way is counted $n_1!\,n_2!\cdots n_N!$ times.")
            self.pause("read")

        with self.stage("n! = W x shuffles"):
            eq1 = MathTex("n!", "=", "W", r"\times", r"n_1!\,n_2!\cdots n_N!", font_size=44).move_to([0, -0.45, 0])
            eq1[0].set_color(INPUT)
            eq1[2].set_color(OUTPUT)
            eq1[4].set_color(INSIGHT)
            self.play(Write(eq1))
            self.say(r"All $n!$ orderings $=$ $W$ ways, each counted $n_1!\,n_2!\cdots n_N!$ times.")
            self.pause("read")

        with self.stage("divide"):
            eq2 = MathTex("W", "=", r"\frac{n!}{n_1!\,n_2!\cdots n_N!}", "=", "n!", r"\prod_{s=1}^{N}",
                          r"\frac{1}{n_s!}", font_size=44)
            eq2[0].set_color(OUTPUT)
            eq2[4].set_color(INPUT)
            color_frac(eq2[2], INPUT, INSIGHT)
            color_frac(eq2[6], TEXT, INSIGHT)
            note = Tex(r"($\prod_{s=1}^{N} a_s$ means $a_1 a_2 \cdots a_N$)", font_size=30)
            VGroup(eq2, note).arrange(RIGHT, buff=0.5).move_to([0, -1.42, 0])
            self.play(Write(eq2))
            self.play(FadeIn(note))
            self.say(r"Divide by the number of times each way is counted.")
            self.pause("think")             # the general result

        with self.stage("checks"):
            v1 = factorial(3) // degeneracy((2, 1))
            v2 = factorial(4) // degeneracy((2, 2))
            self.say(r"Check: $3!/(2!\,1!) = " + str(v1) + r"$ and $4!/(2!\,2!) = " + str(v2) +
                     r"$, as we counted.\\An empty box has $0! = " + str(factorial(0)) +
                     r"$: nothing to shuffle, so it changes nothing.")
            self.pause("think")
