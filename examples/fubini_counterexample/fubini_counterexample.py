"""Fubini counterexample: why the order of integration picks the sign.

Five clips, one Scene each:
  TwoLobes, OrderPicksAPath, TheAngleDecides, CancellationLeavesAStrip, TheStripThatWontVanish

Storyboard:   plan.md (in this folder)
Maths checks: verify.py (every value shown on screen is computed
              here from the formulas verified there, never typed in)
"""

import numpy as np
from manim import (
    DL, DOWN, LEFT, PI, RIGHT, UL, UP, UR,
    Arc, Create, CurvedDoubleArrow, DashedLine, DashedVMobject, DecimalNumber, Dot, FadeIn, FadeOut,
    ImageMobject, Indicate, Line, MathTex, Polygon, ReplacementTransform, Rotate, ShowPassingFlash, SurroundingRectangle,
    Tex, ValueTracker, VGroup, VMobject, Write, Arrow, always_redraw,
)
from manim import Axes

from utils.layout import RIGHT_PANEL, LessonScene, equation_stack, fit, make_title
from utils.palette import AUXILIARY, BACKGROUND, ERROR, INPUT, INSIGHT, MUTED, TEXT

# Lesson convention (see storyboard colour map): blue / coral mean the SIGN of f here.
POS = INPUT   # f > 0
NEG = ERROR   # f < 0
PI4 = np.pi / 4

# z-order, back to front (paths above the cut-off edge: the trails along the axes must stay visible)
Z_HEAT, Z_OVERLAY, Z_DECOR, Z_REGION, Z_EDGE, Z_PATH, Z_DOT, Z_LABEL = range(8)


def ramp(v, start, width):
    """0 below `start`, rising linearly to 1 over `width`: fades things out as a value reaches 0."""
    return float(np.clip((v - start) / width, 0, 1))


# ---------------------------------------------------------------- maths (verified in the storyboard script)

def f(x, y):
    with np.errstate(divide="ignore", invalid="ignore"):
        return (x**2 - y**2) / (x**2 + y**2) ** 2


def I_cut(e, d):
    """Integral of f over [e,1] x [d,1]. arctan2 keeps e = 0 or d = 0 exact (not both)."""
    return np.arctan2(1, e) - np.arctan2(d, e) - PI4 + np.arctan(d)


def S_strip(d):
    """Integral of f over the strip [0,d] x [d,1] (the y-axis strip once eps = 0)."""
    return PI4 - np.arctan2(1, d)


def sign_color(v, tol=5e-4):
    return POS if v > tol else NEG if v < -tol else TEXT


# ---------------------------------------------------------------- drawing helpers

class Plane01:
    """Maps maths coordinates to the screen: (0,0) at `origin`, `unit` scene units per maths unit."""

    def __init__(self, origin, unit):
        self.o = np.array(origin, dtype=float)
        self.u = unit

    def p(self, x, y):
        return self.o + self.u * np.array([x, y, 0.0])

    def heat(self, x1=1.0, y1=1.0):
        """Opaque image of sign(f) over [0,x1] x [0,y1]: blue f > 0, coral f < 0, brighter as |f| grows."""
        px = 140 * self.u                                    # ~1080p pixel density
        nx, ny = max(2, round(px * x1)), max(2, round(px * y1))
        xs = (np.arange(nx) + 0.5) / nx * x1
        ys = (np.arange(ny)[::-1] + 0.5) / ny * y1           # image row 0 is the top
        X, Y = np.meshgrid(xs, ys)
        F = f(X, Y)
        a = (0.85 * (1 - np.exp(-np.abs(F) / 2)))[..., None]
        col = np.where(F[..., None] > 0, POS.to_rgb(), NEG.to_rgb())
        rgb = (1 - a) * BACKGROUND.to_rgb() + a * col
        img = ImageMobject((np.clip(rgb, 0, 1) * 255).astype(np.uint8))
        img.stretch_to_fit_width(self.u * x1).stretch_to_fit_height(self.u * y1)
        img.move_to(self.p(0, 0), aligned_edge=DL)
        return img.set_z_index(Z_HEAT)


def square_decor(P, font_size=32, diagonal=True):
    """Axes, frame, dashed diagonal and 0/1 labels for the unit square."""
    ax = Axes(x_range=[0, 1, 1], y_range=[0, 1, 1], x_length=P.u, y_length=P.u, tips=False,
              axis_config={"color": TEXT, "stroke_width": 2, "include_ticks": False})
    ax.shift(P.p(0, 0) - ax.c2p(0, 0))
    frame = VMobject(stroke_color=MUTED, stroke_width=2).set_points_as_corners([P.p(1, 0), P.p(1, 1), P.p(0, 1)])
    labels = VGroup(
        MathTex("0", font_size=font_size).move_to(P.p(0, 0) + 0.25 * DL),
        MathTex("1", font_size=font_size).move_to(P.p(1, 0) + 0.3 * DOWN),
        MathTex("1", font_size=font_size).move_to(P.p(0, 1) + 0.3 * LEFT),
        MathTex("x", font_size=font_size).move_to(P.p(1, 0) + 0.35 * RIGHT),
        MathTex("y", font_size=font_size).move_to(P.p(0, 1) + 0.35 * UP),
    )
    parts = [ax, frame, labels]
    if diagonal:
        parts.insert(2, DashedLine(P.p(0, 0), P.p(1, 1), color=MUTED, stroke_width=2, dash_length=0.1))
    return VGroup(*parts).set_z_index(Z_DECOR)


class Cutoff:
    """Live picture of R = [e,1] x [d,1] on plane P; e_fn and d_fn return the current eps and delta."""

    def __init__(self, P, e_fn, d_fn, font_size=34):
        self.overlay = always_redraw(lambda: Polygon(
            P.p(0, 0), P.p(1, 0), P.p(1, d_fn()), P.p(e_fn(), d_fn()), P.p(e_fn(), 1), P.p(0, 1),
            stroke_width=0, fill_color=BACKGROUND, fill_opacity=0.8).set_z_index(Z_OVERLAY))
        # R's two inner edges; each fades as it reaches an axis, so the axes don't turn lavender
        self.edge = always_redraw(lambda: VGroup(
            Line(P.p(e_fn(), d_fn()), P.p(e_fn(), 1)).set_stroke(AUXILIARY, 3, ramp(e_fn(), 0, 0.03)),
            Line(P.p(e_fn(), d_fn()), P.p(1, d_fn())).set_stroke(AUXILIARY, 3, ramp(d_fn(), 0, 0.03)),
        ).set_z_index(Z_EDGE))
        # dashed guides from the corner to the axes, only while the corner is off that axis
        self.guides = always_redraw(lambda: VGroup(*[
            DashedVMobject(Line(P.p(e_fn(), d_fn()), end), num_dashes=10).set_stroke(AUXILIARY, 2, 0.8)
            for end, off_axis in ((P.p(e_fn(), 0), e_fn()), (P.p(0, d_fn()), d_fn()))
            if off_axis > 0.01 and np.linalg.norm(end - P.p(e_fn(), d_fn())) > 0.05
        ]).set_z_index(Z_EDGE))
        self.dot = always_redraw(lambda: Dot(P.p(e_fn(), d_fn()), radius=0.07, color=TEXT).set_z_index(Z_DOT))
        self.eps_label = MathTex(r"\varepsilon", font_size=font_size).set_z_index(Z_LABEL)
        self.dlt_label = MathTex(r"\delta", font_size=font_size).set_z_index(Z_LABEL)
        # labels fade out as their value reaches 0, rather than piling onto the origin's "0"
        self.eps_label.add_updater(lambda m: m.move_to(P.p(e_fn(), 0) + 0.32 * DOWN).set_opacity(ramp(e_fn(), 0.02, 0.06)))
        self.dlt_label.add_updater(lambda m: m.move_to(P.p(0, d_fn()) + 0.32 * LEFT).set_opacity(ramp(d_fn(), 0.02, 0.06)))

    def all(self):
        return VGroup(self.overlay, self.edge, self.guides, self.dot, self.eps_label, self.dlt_label)


def live_value(lhs_tex, fn, font_size=40, decimals=3, signed=True, colored=True, unit=None):
    """'lhs = <number>' where the number tracks fn() every frame (coloured by sign)."""
    lhs = MathTex(lhs_tex, font_size=font_size)
    num = DecimalNumber(fn(), num_decimal_places=decimals, include_sign=signed, font_size=font_size, unit=unit)
    row = VGroup(lhs, num).arrange(RIGHT, buff=0.2)

    def update(m):
        v = fn()
        if signed and abs(v) < 5e-4:
            v = 0.0
        m.set_value(v)
        m.set_color(sign_color(v) if colored else TEXT)
        if signed:
            # Show "0.000", not "+0.000", by hiding the sign glyph. Don't toggle include_sign: that
            # changes the glyph count, and animations that copy this mobject (FadeIn) then crash.
            m[0].set_opacity(0 if v == 0 else 1)
        m.next_to(lhs, RIGHT, buff=0.2)

    num.add_updater(update)
    return row


def rows(*mobs, buff=0.4):
    """Right-panel column: each row fitted to the panel width, stacked top-left."""
    for m in mobs:
        fit(m, max_width=RIGHT_PANEL.width - 0.4)
    return equation_stack(*mobs, buff=buff)


P_MAIN = Plane01(origin=(-5.9, -3.0, 0), unit=5.0)


# ---------------------------------------------------------------- 1. TwoLobes

class TwoLobes(LessonScene):
    def construct(self):
        P = P_MAIN
        title = make_title("Same square, two answers?")
        heat, decor = P.heat(), square_decor(P)
        diag_label = MathTex("y = x", font_size=32, color=TEXT).move_to(P.p(1, 1) + 0.5 * UR)   # MUTED was too faint
        pos_lab = MathTex("f>0", color=POS, font_size=38).move_to(P.p(0.72, 0.2))
        neg_lab = MathTex("f<0", color=NEG, font_size=38).move_to(P.p(0.2, 0.72))
        for lab in (pos_lab, neg_lab):
            lab.set_stroke(BACKGROUND, 6, background=True).set_z_index(Z_LABEL)
        swap = CurvedDoubleArrow(P.p(0.66, 0.34), P.p(0.34, 0.66), angle=-PI / 3,
                                 color=AUXILIARY, stroke_width=3, tip_length=0.18).set_z_index(Z_LABEL)

        f_def = MathTex(r"f(x,y)", r"=", r"\frac{x^2-y^2}{(x^2+y^2)^2}", r"=", r"\frac{\cos 2\theta}{r^2}", font_size=40)
        anti = VGroup(
            MathTex(r"f(y,x) = -f(x,y)", font_size=40),
            Tex(r"reflecting in $y=x$ swaps the lobes", font_size=32),
        ).arrange(DOWN, aligned_edge=LEFT, buff=0.15)
        # brackets make the inner integral explicit: the order is the whole point
        dxdy = MathTex(r"\int_0^1\!\Big(\int_0^1 f\,dx\Big)\,dy", r"=", r"-\frac{\pi}{4}", font_size=40)
        dydx = MathTex(r"\int_0^1\!\Big(\int_0^1 f\,dy\Big)\,dx", r"=", r"+\frac{\pi}{4}", font_size=40)
        dxdy[2].set_color(NEG)
        dydx[2].set_color(POS)
        # three short lines: as two, the first line was too wide and fit() shrank it below caption size
        why = Tex(r"How? Near $(0,0)$, $|f| \sim 1/r^2$,\\"
                  r"so $\iint |f|\,dA = \infty$:\\"
                  r"Fubini's theorem doesn't apply.", font_size=32, tex_environment="flushleft", color=INSIGHT)
        rows(f_def, anti, dxdy, dydx, why, buff=0.32)

        # One Create(decor) gave each of its 44 pieces an equal turn: the 36 dashes of the diagonal
        # took 3.3 s, the box snapped in (0.3 s) and the labels popped (0.45 s). Each part gets its own step.
        axes, frame, diagonal, labels = decor
        with self.stage("the landscape"):
            self.play(Write(title[0]), Create(title[1]))
            self.play(FadeIn(heat), Create(VGroup(axes, frame)), run_time=2)
            self.play(Write(labels))
            self.play(Create(diagonal), run_time=1.6)
            self.play(FadeIn(diag_label))
            self.pause("read")

        with self.stage("the function"):
            self.play(Write(f_def))
            self.play(FadeIn(pos_lab), FadeIn(neg_lab))
            self.pause("read")

        with self.stage("antisymmetry"):
            self.play(Write(anti[0]), Create(swap))
            self.play(FadeIn(anti[1]))
            self.pause("read")

        with self.stage("two answers"):
            self.play(Write(dxdy))
            self.pause("read")
            self.play(Write(dydx))
            self.pause("think")             # same square, two answers: the puzzle the video answers

        with self.stage("how"):
            self.play(Write(why))
            self.pause("think")


# ---------------------------------------------------------------- 2. OrderPicksAPath

class OrderPicksAPath(LessonScene):
    def construct(self):
        P = P_MAIN
        title = make_title("Which way do we walk into the corner?")
        heat, decor = P.heat(), square_decor(P)
        eps, dlt = ValueTracker(0.35), ValueTracker(0.35)
        cut = Cutoff(P, eps.get_value, dlt.get_value)

        # each bound tied to its variable: no product-domain subscripts to decode
        defn = VGroup(
            MathTex(r"I(\varepsilon,\delta) = \int_{y=\delta}^{1}\int_{x=\varepsilon}^{1} f\,dx\,dy", font_size=40),
            Tex(r"With the corner cut out, $f$ is bounded,\\so here both orders give the same $I$.",
                font_size=30, tex_environment="flushleft"),
        ).arrange(DOWN, aligned_edge=LEFT, buff=0.15)
        readout = live_value(r"I(\varepsilon,\delta) =", lambda: I_cut(eps.get_value(), dlt.get_value()))
        texts = {
            "dx_in": r"$dx$ inner: every slice has $y \ge \delta > 0$,\\so it can run to $x = 0$: $\varepsilon \to 0$ first",
            "dy_out": r"$dy$ outer: then $\delta \to 0$",
            "dy_in": r"$dy$ inner: every slice has $x \ge \varepsilon > 0$,\\so it can run to $y = 0$: $\delta \to 0$ first",
            "dx_out": r"$dx$ outer: then $\varepsilon \to 0$",
        }
        cap = {k: Tex(v, font_size=34, tex_environment="flushleft") for k, v in texts.items()}
        res_y = Tex(r"$dx$ first: hugs the $y$-axis $\Rightarrow$ ", r"$-\pi/4$", font_size=36)
        res_x = Tex(r"$dy$ first: hugs the $x$-axis $\Rightarrow$ ", r"$+\pi/4$", font_size=36)
        res_y[1].set_color(NEG)
        res_x[1].set_color(POS)
        cap["moral"] = Tex(r"the order of integration decides\\which axis the corner hugs", font_size=34,
                           tex_environment="flushleft", color=INSIGHT)
        rows(defn, readout, cap["dx_in"], res_y, res_x, buff=0.5)
        for k in ("dy_out", "dy_in", "dx_out", "moral"):
            cap[k].move_to(cap["dx_in"], aligned_edge=UL)

        def path(a, b, color):
            return Line(P.p(*a), P.p(*b), color=color, stroke_width=7).set_z_index(Z_PATH)

        y_legs = [path((0.35, 0.35), (0, 0.35), NEG), path((0, 0.35), (0, 0), NEG)]
        x_legs = [path((0.35, 0.35), (0.35, 0), POS), path((0.35, 0), (0, 0), POS)]
        ys, xs = ValueTracker(0.9), ValueTracker(0.9)
        h_slice = always_redraw(lambda: Line(P.p(eps.get_value(), ys.get_value()), P.p(1, ys.get_value()),
                                             color=TEXT, stroke_width=5).set_z_index(Z_PATH))
        v_slice = always_redraw(lambda: Line(P.p(xs.get_value(), dlt.get_value()), P.p(xs.get_value(), 1),
                                             color=TEXT, stroke_width=5).set_z_index(Z_PATH))

        with self.stage("cut out the corner"):
            self.play(FadeIn(heat), FadeIn(decor), Write(title[0]), Create(title[1]), run_time=1.2)
            self.play(FadeIn(cut.all()), Write(defn), FadeIn(readout))
            self.pause("read")

        with self.stage("dx inner"):            # horizontal slices, eps -> 0 first
            self.play(FadeIn(cap["dx_in"]), Create(h_slice))
            self.pause("read")              # why eps can go first, before the slices sweep
            self.play(ys.animate.set_value(0.42), run_time=1.5)
            self.pause("none")              # down and back up: one sweep
            self.play(ys.animate.set_value(0.65), run_time=1)
            self.pause("register")
            self.play(eps.animate.set_value(0), Create(y_legs[0]), run_time=2)
            self.pause("register")

        with self.stage("then dy outer"):       # delta -> 0, hugging the y-axis
            self.play(FadeOut(h_slice), ReplacementTransform(cap["dx_in"], cap["dy_out"]))
            self.pause("read")
            self.play(dlt.animate.set_value(1e-4), Create(y_legs[1]), run_time=2.5)
            self.pause("register")
            self.play(Write(res_y))
            self.pause("read")

        with self.stage("dy inner"):            # the other order, mirrored
            self.play(eps.animate.set_value(0.35), dlt.animate.set_value(0.35),
                      ReplacementTransform(cap["dy_out"], cap["dy_in"]), run_time=1.5)
            self.pause("read")              # the corner is back; read the new caption before the slices sweep
            self.play(Create(v_slice))
            self.play(xs.animate.set_value(0.42), run_time=1.5)
            self.pause("none")              # down and back up: one sweep
            self.play(xs.animate.set_value(0.65), run_time=1)
            self.pause("register")
            self.play(dlt.animate.set_value(0), Create(x_legs[0]), run_time=2)
            self.pause("register")

        with self.stage("then dx outer"):
            self.play(FadeOut(v_slice), ReplacementTransform(cap["dy_in"], cap["dx_out"]))
            self.pause("read")
            self.play(eps.animate.set_value(1e-4), Create(x_legs[1]), run_time=2.5)
            self.pause("register")
            self.play(Write(res_x))
            self.pause("read")

        with self.stage("both trails"):
            self.play(ReplacementTransform(cap["dx_out"], cap["moral"]),
                      Indicate(VGroup(*y_legs), color=NEG), Indicate(VGroup(*x_legs), color=POS))
            self.pause("think")


# ---------------------------------------------------------------- 3. TheAngleDecides

class TheAngleDecides(LessonScene):
    def construct(self):
        P = P_MAIN
        title = make_title("Where is the order hiding in the formula?")
        heat, decor = P.heat(), square_decor(P)
        rho, phi = ValueTracker(0.42), ValueTracker(np.deg2rad(60))

        def e_now():
            return rho.get_value() * np.cos(phi.get_value())

        def d_now():
            return rho.get_value() * np.sin(phi.get_value())

        cut = Cutoff(P, e_now, d_now)

        def unit_dir(a):
            return np.array([np.cos(a), np.sin(a), 0.0])

        ray = always_redraw(lambda: DashedVMobject(
            Line(P.p(0, 0), P.p(0, 0) + 0.62 * P.u * unit_dir(phi.get_value())), num_dashes=16
        ).set_stroke(INSIGHT, 3).set_z_index(Z_PATH))
        # radius 1.1 leaves room round the phi label inside it (at 0.9 the label touched the arc)
        arc = always_redraw(lambda: Arc(radius=1.1, start_angle=0, angle=max(phi.get_value(), 1e-3),
                                        arc_center=P.p(0, 0), color=INSIGHT, stroke_width=3).set_z_index(Z_PATH))
        phi_lab = MathTex(r"\varphi", color=INSIGHT, font_size=38).set_z_index(Z_LABEL)
        phi_lab.set_stroke(BACKGROUND, 6, background=True)
        # inside the arc, never past 20 degrees: keeps it off the diagonal (45) and the corner's guide lines
        phi_lab.add_updater(lambda m: m.move_to(
            P.p(0, 0) + 0.7 * unit_dir(min(phi.get_value() / 2, np.deg2rad(20)))
        ).set_opacity(ramp(phi.get_value(), 0.3, 0.12)))

        # extra space each side of the boxed term, so the box clears the minus signs
        formula = MathTex(r"I =", r"\tan^{-1}\frac{1}{\varepsilon}", r"\;-\;\;", r"\tan^{-1}\frac{\delta}{\varepsilon}",
                          r"\;\;-\;\frac{\pi}{4}+\tan^{-1}\delta", font_size=40)
        angle_note = MathTex(r"\tan^{-1}\frac{\delta}{\varepsilon}", r"= \varphi", r"\text{, the corner's angle}",
                             font_size=36, color=INSIGHT)
        values = VGroup(
            live_value(r"I(\varepsilon,\delta) =", lambda: I_cut(e_now(), d_now()), font_size=36),
            live_value(r"\varphi =", lambda: np.rad2deg(phi.get_value()), font_size=36, decimals=0,
                       signed=False, colored=False, unit=r"^\circ"),
        ).arrange(RIGHT, buff=0.6)
        # each term's limit first, then the sum (one wide underbraced line had to shrink to fit)
        limit_terms = MathTex(r"\varepsilon,\delta \to 0:\quad \tan^{-1}\tfrac{1}{\varepsilon} \to \tfrac{\pi}{2},"
                              r"\quad \tan^{-1}\delta \to 0", font_size=36)
        limit_sum = MathTex(r"\text{so}\quad I \to \frac{\pi}{2} - \varphi - \frac{\pi}{4} + 0", r"=",
                            r"\frac{\pi}{4} - \varphi", font_size=36)
        limit_sum[2].set_color(INSIGHT)
        limit = VGroup(limit_terms, limit_sum).arrange(DOWN, aligned_edge=LEFT, buff=0.18)
        cases = VGroup(
            Tex(r"$\varphi \to 90^\circ$, hugging the $y$-axis: ", r"$-\pi/4$", font_size=34),
            Tex(r"$\varphi = 45^\circ$, the diagonal: ", r"$0$", font_size=34),
            Tex(r"$\varphi \to 0^\circ$, hugging the $x$-axis: ", r"$+\pi/4$", font_size=34),
        ).arrange(DOWN, aligned_edge=LEFT, buff=0.15)
        cases[0][1].set_color(NEG)
        cases[2][1].set_color(POS)
        rows(formula, angle_note, values, limit, cases, buff=0.42)
        box = SurroundingRectangle(formula[3], color=INSIGHT, buff=0.08)

        with self.stage("the formula"):
            self.play(FadeIn(heat), FadeIn(decor), FadeIn(cut.all()), Write(title[0]), Create(title[1]), run_time=1.2)
            self.play(Write(formula))
            self.pause("read")

        with self.stage("the corner's angle"):  # the order-dependent term is the corner's angle
            self.play(Create(ray), Create(arc), FadeIn(phi_lab), Create(box))
            self.play(Write(angle_note))
            self.pause("think")             # the key insight: tan^-1(delta/eps) is the angle

        with self.stage("shrink along the ray"):
            self.play(FadeIn(values))
            self.pause("read")              # the starting values, before the corner moves
            self.play(rho.animate.set_value(1e-4), run_time=3)
            self.pause("register")
            self.play(Write(limit))
            self.pause("think")             # I -> pi/4 - phi

        with self.stage("every direction"):     # every direction gives its own answer
            for i, target, rt in ((0, np.pi / 2, 1.5), (1, np.pi / 4, 2), (2, 0.0, 2)):
                self.play(phi.animate.set_value(target), run_time=rt)
                self.pause("register")
                self.play(FadeIn(cases[i]))
                self.pause("think" if i == 2 else "read")


# ---------------------------------------------------------------- 4. CancellationLeavesAStrip

class CancellationLeavesAStrip(LessonScene):
    def construct(self):
        P = P_MAIN
        title = make_title("Why negative along the $y$-axis?")
        heat, decor = P.heat(), square_decor(P)
        eps, dlt = ValueTracker(0.06), ValueTracker(0.3)
        e_now, d_now = eps.get_value, dlt.get_value
        cut = Cutoff(P, e_now, d_now)

        def square_outline():
            m = max(e_now(), d_now())
            return Polygon(P.p(m, m), P.p(1, m), P.p(1, 1), P.p(m, 1), stroke_color=TEXT, stroke_width=3,
                           fill_opacity=0).set_z_index(Z_REGION)

        def strip_outline():
            e, d = e_now(), d_now()
            if abs(e - d) < 2e-3:
                return VMobject().set_z_index(Z_REGION)
            if e < d:   # strip [e,d] x [d,1] along the y-axis
                corners, color = [(e, d), (d, d), (d, 1), (e, 1)], NEG
            else:       # strip [e,1] x [d,e] along the x-axis
                corners, color = [(e, d), (1, d), (1, e), (e, e)], POS
            return Polygon(*[P.p(*c) for c in corners], stroke_color=color, stroke_width=6,
                           fill_opacity=0).set_z_index(Z_REGION)

        sq, strip = always_redraw(square_outline), always_redraw(strip_outline)

        m0 = 0.3
        tri_pos = Polygon(P.p(m0, m0), P.p(1, m0), P.p(1, 1), stroke_width=0, fill_color=POS,
                          fill_opacity=0.55).set_z_index(Z_REGION)
        tri_neg = Polygon(P.p(m0, m0), P.p(m0, 1), P.p(1, 1), stroke_width=0, fill_color=NEG,
                          fill_opacity=0.55).set_z_index(Z_REGION)

        split = Tex(r"$R$ = symmetric square $+$ strip", font_size=36)
        square_zero = VGroup(
            MathTex(r"\iint_{\text{square}} f\,dA = 0", font_size=40),
            Tex(r"reflect in $y=x$: same square, $f \mapsto -f$", font_size=32),
        ).arrange(DOWN, aligned_edge=LEFT, buff=0.15)
        I_strip = MathTex(r"I(\varepsilon,\delta) = \iint_{\text{strip}} f\,dA", font_size=40)
        readout = live_value(r"I(\varepsilon,\delta) =", lambda: I_cut(e_now(), d_now()), font_size=38)
        verdict = {
            "neg": Tex(r"strip lies above $y=x$, where $f<0$: ", r"$I<0$", font_size=34),
            "pos": Tex(r"strip lies below $y=x$, where $f>0$: ", r"$I>0$", font_size=34),
            "zero": Tex(r"$\varepsilon=\delta$: no strip at all: ", r"$I=0$ exactly", font_size=34),
        }
        verdict["neg"][1].set_color(NEG)
        verdict["pos"][1].set_color(POS)
        rows(split, square_zero, I_strip, readout, verdict["neg"], buff=0.5)
        for k in ("pos", "zero"):
            fit(verdict[k], max_width=RIGHT_PANEL.width - 0.4).move_to(verdict["neg"], aligned_edge=UL)

        with self.stage("split the region"):
            self.play(FadeIn(heat), FadeIn(decor), FadeIn(cut.all()), Write(title[0]), Create(title[1]), run_time=1.2)
            self.play(Create(sq), Create(strip), Write(split))
            self.pause("read")

        with self.stage("the square cancels"):  # its blue half reflects onto its coral half
            self.play(FadeIn(tri_pos), FadeIn(tri_neg))
            self.pause("register")          # see the two halves before one is flipped
            flip = tri_pos.copy()
            self.play(Rotate(flip, PI, axis=np.array([1.0, 1.0, 0.0]), about_point=P.p(m0, m0)), run_time=1.5)
            self.pause("register")          # the flipped blue half lands exactly on the coral half
            self.play(FadeOut(flip), FadeOut(tri_pos), FadeOut(tri_neg), Write(square_zero))
            self.pause("read")

        with self.stage("the strip"):           # so everything is in the strip, which lies in the coral lobe
            # (strip is redrawn every frame, so flash a static copy rather than Indicate the live one)
            self.play(ShowPassingFlash(strip_outline().set_stroke(width=14), time_width=0.6, run_time=1.5),
                      Write(I_strip))
            self.play(FadeIn(readout), Write(verdict["neg"]))
            self.pause("think")             # the answer to the title's question

        with self.stage("mirror"):              # corner near the x-axis
            self.play(eps.animate.set_value(0.3), dlt.animate.set_value(0.06),
                      ReplacementTransform(verdict["neg"], verdict["pos"]), run_time=2)
            self.pause("read")

        with self.stage("the diagonal"):        # nothing left over
            self.play(dlt.animate.set_value(0.3), ReplacementTransform(verdict["pos"], verdict["zero"]), run_time=2)
            self.pause("think")


# ---------------------------------------------------------------- 5. TheStripThatWontVanish

P_SMALL = Plane01(origin=(-5.9, -2.7, 0), unit=3.6)
P_ZOOM = Plane01(origin=(-1.2, -2.7, 0), unit=0.6)   # clear of the small square's "x" label
ZOOM_TOP = 8.5   # zoom panel shows v in [0, 8.5]; top stays below the title rule


class TheStripThatWontVanish(LessonScene):
    def construct(self):
        P, Z = P_SMALL, P_ZOOM
        title = make_title("Why doesn't the thin strip vanish?")
        heat, decor = P.heat(), square_decor(P, font_size=30)
        dlt = ValueTracker(0.5)
        d_now = dlt.get_value
        cut = Cutoff(P, lambda: 0.0, d_now, font_size=32)

        sq = always_redraw(lambda: Polygon(P.p(d_now(), d_now()), P.p(1, d_now()), P.p(1, 1), P.p(d_now(), 1),
                                           stroke_color=TEXT, stroke_width=2, stroke_opacity=0.7,
                                           fill_opacity=0).set_z_index(Z_REGION))
        strip = always_redraw(lambda: Polygon(P.p(0, d_now()), P.p(d_now(), d_now()), P.p(d_now(), 1), P.p(0, 1),
                                              stroke_color=NEG, stroke_width=5, fill_opacity=0).set_z_index(Z_REGION))

        # zoomed view: (x, y) -> (x/delta, y/delta); the landscape looks the same, the strip becomes [0,1] x [1, 1/delta]
        z_heat = Z.heat(1, ZOOM_TOP)
        z_axes = Axes(x_range=[0, 1, 1], y_range=[0, ZOOM_TOP, 1], x_length=Z.u, y_length=Z.u * ZOOM_TOP, tips=False,
                      axis_config={"color": TEXT, "stroke_width": 2, "include_ticks": False})
        z_axes.shift(Z.p(0, 0) - z_axes.c2p(0, 0)).set_z_index(Z_DECOR)
        z_cut = Polygon(Z.p(0, 0), Z.p(1, 0), Z.p(1, 1), Z.p(0, 1), stroke_width=0, fill_color=BACKGROUND,
                        fill_opacity=0.8).set_z_index(Z_OVERLAY)
        z_one = MathTex("1", font_size=28).move_to(Z.p(0, 1) + 0.28 * LEFT).set_z_index(Z_LABEL)
        z_caption = Tex(r"zoomed $\times\,1/\delta$", font_size=28).move_to(Z.p(0.5, 0) + 0.65 * DOWN)

        def z_strip():
            top = min(1 / d_now(), ZOOM_TOP)
            pts = [Z.p(1, top), Z.p(1, 1), Z.p(0, 1), Z.p(0, top)]
            if 1 / d_now() <= ZOOM_TOP:      # closed; open-topped once it runs off the panel
                pts.append(Z.p(1, top))
            return VMobject(stroke_color=NEG, stroke_width=5).set_points_as_corners(pts).set_z_index(Z_REGION)

        zs = always_redraw(z_strip)
        link_y = Z.p(0, 1.35)[1]  # just above the strip's base; the 1/delta marker never goes below v = 2
        link = Arrow([P.p(1, 0)[0] + 0.15, link_y, 0], [Z.p(0, 0)[0] - 0.4, link_y, 0], buff=0, color=AUXILIARY,
                     stroke_width=3, max_tip_length_to_length_ratio=0.35).set_z_index(Z_LABEL)
        # zoomed coordinates get their own names (u, v), never recycled x, y
        z_u = MathTex("u", font_size=28).move_to(Z.p(1, 0) + 0.3 * RIGHT).set_z_index(Z_LABEL)
        z_v = MathTex("v", font_size=28).move_to(Z.p(0, ZOOM_TOP - 0.4) + 0.3 * LEFT).set_z_index(Z_LABEL)
        z_top = MathTex(r"1/\delta", font_size=26).set_z_index(Z_LABEL)   # the strip's top edge, v = 1/delta
        z_top.add_updater(lambda m: m.move_to(Z.p(0, min(1 / d_now(), ZOOM_TOP)) + 0.42 * LEFT).set_opacity(
            ramp(ZOOM_TOP - 0.8 - 1 / d_now(), 0, 0.5)))
        zoom_group = VGroup(z_axes, z_cut, z_one, z_u, z_v, z_top, z_caption, zs, link)

        # the question sits over the picture it is about, in the space above the small square
        puzzle = Tex(r"thinner strip, \emph{bigger} integral?", font_size=32)
        puzzle.move_to([P.p(0, 0)[0] - 0.3, P.p(0, 1)[1] + 1.1, 0], aligned_edge=LEFT)   # clear of the zoom panel's v

        d_row = live_value(r"\delta =", d_now, font_size=38, signed=False, colored=False)
        s_row = live_value(r"\iint_{\text{strip}} f\,dA =", lambda: S_strip(d_now()), font_size=38)
        zoom_txt = Tex(r"Zoom in by $1/\delta$: $\;u = x/\delta,\ v = y/\delta$.\\"
                       r"The strip $\,0 \le x \le \delta,\ \delta \le y \le 1$\\"
                       r"becomes $\,0 \le u \le 1,\ 1 \le v \le 1/\delta$.", font_size=32, tex_environment="flushleft")
        equal = MathTex(r"\iint_{\text{strip}} f\,dA = \int_{v=1}^{1/\delta}\int_{u=0}^{1} f(u,v)\,du\,dv", font_size=36)
        cancel = Tex(r"because $f(\delta u,\delta v) = \delta^{-2} f(u,v)$\\"
                     r"and $dA = \delta^{2}\,du\,dv$: the $\delta$'s cancel.", font_size=32, tex_environment="flushleft")
        limit = MathTex(r"\delta \to 0:\ \int_{v=1}^{\infty}\int_{u=0}^{1} f\,du\,dv", r"=", r"-\frac{\pi}{4}",
                        font_size=36)
        limit[2].set_color(NEG)
        mirror = Tex(r"Mirror image, the $x$-axis strip: ", r"$+\pi/4$", font_size=32)
        mirror[1].set_color(POS)
        # both readouts on one row: a taller column gets scaled down as a whole, shrinking every line
        rows(VGroup(d_row, s_row).arrange(RIGHT, buff=0.7), zoom_txt, equal, cancel, limit, mirror, buff=0.32)

        with self.stage("the strip"):           # eps = 0: the strip along the y-axis
            self.play(FadeIn(heat), FadeIn(decor), FadeIn(cut.all()), Write(title[0]), Create(title[1]), run_time=1.2)
            self.play(Create(sq), Create(strip), FadeIn(d_row), FadeIn(s_row))
            self.pause("read")

        with self.stage("thinner strip"):       # thinner strip, bigger integral
            self.play(dlt.animate.set_value(0.05), run_time=3)
            self.pause("register")
            self.play(Write(puzzle))
            self.pause("think")             # a question posed

        with self.stage("zoom in"):             # zoom in by 1/delta: same landscape, strip 0<=u<=1, 1<=v<=1/delta
            self.play(dlt.animate.set_value(0.5), run_time=1.5)
            self.pause("register")
            self.play(FadeIn(z_heat), FadeIn(zoom_group))
            self.play(Write(zoom_txt))
            self.pause("read")
            self.play(Write(equal))
            self.play(FadeIn(cancel))
            self.pause("think")             # the key step: the deltas cancel

        with self.stage("delta to 0"):          # the zoomed strip runs off to infinity, the integral to -pi/4
            self.play(dlt.animate.set_value(0.01), run_time=3.5)
            self.pause("register")
            self.play(Write(limit))
            self.pause("read")
            self.play(Write(mirror))
            self.pause("think")
