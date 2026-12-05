"""Calibration scene: LaTeX, colour roles, title zone, split screen, layout audit.

Storyboard: plan.md (in this folder)
"""

import numpy as np
from manim import (
    RIGHT, ApplyMatrix, Arrow, Create, FadeIn, GrowArrow, Matrix, MathTex, NumberPlane,
    Tex, Transform, TransformFromCopy, VGroup, Write,
)

from utils.layout import LEFT_PANEL, LessonScene, equation_stack, make_title
from utils.palette import BACKGROUND, BASIS_I, BASIS_J, INPUT, INSIGHT, MUTED

A = np.array([[1, -1], [1, 0]])
GRID_R = 2.5  # moving grid spans [-R, R]^2; NumberPlane omits lines AT the range ends, so 2.5 gives lines to +/-2
UNIT = 0.6    # scene units per grid unit: A maps the grid to |x| <= 2R = 5 -> 3.0, LEFT_PANEL half-width

# On-screen numbers come from the computation, not typed by hand.
I_IMG = A @ np.array([1, 0])
J_IMG = A @ np.array([0, 1])


def column(v, color):
    m = Matrix([[str(int(x))] for x in v])
    m.get_entries().set_color(color)
    return m


class LinearTransformIntuition(LessonScene):
    def construct(self):
        origin = LEFT_PANEL.center

        # 1. Title (question, not definition)
        title = make_title("Where do the basis vectors go?")
        self.play(Write(title[0]), Create(title[1]), run_time=1.2)
        self.wait(0.5)

        # 2. Grids: a faint fixed reference, and the blue grid that will move
        reference = NumberPlane(
            x_range=[-5, 5], y_range=[-5, 5], x_length=10 * UNIT, y_length=10 * UNIT,
            background_line_style={"stroke_color": MUTED, "stroke_width": 1, "stroke_opacity": 0.45},
            axis_config={"stroke_color": MUTED, "stroke_opacity": 0.8},
        ).move_to(origin)
        grid = NumberPlane(
            x_range=[-GRID_R, GRID_R], y_range=[-GRID_R, GRID_R],
            x_length=2 * GRID_R * UNIT, y_length=2 * GRID_R * UNIT,
            background_line_style={"stroke_color": INPUT, "stroke_width": 2, "stroke_opacity": 0.8},
        ).move_to(origin)
        self.play(FadeIn(reference), Create(grid), run_time=2)
        self.wait(1)

        # 3. Basis vectors. Each label sits at the centre of the grid cell beside its
        #    vector and later moves by the same matrix, so it rides the grid and stays
        #    mid-cell (never on a grid line) before, during and after the transform.
        def to_scene(p):
            return origin + UNIT * np.array([p[0], p[1], 0.0])

        def arrow_to(v, color):
            return Arrow(origin, to_scene(v), buff=0, color=color, stroke_width=6,
                         max_tip_length_to_length_ratio=0.3)

        # Grid units. I_SPOT is the cell beyond i-hat's tip: A sends it to (1, 1.5), just
        # above the new tip. (The cell beside the shaft is squeezed by the shear and the
        # label ends up touching the arrowhead.)
        I_SPOT = np.array([1.5, 0.5])
        J_SPOT = np.array([-0.5, 0.5])   # cell left of j-hat; A sends it to (-1, -0.5), under the new tip

        i_vec, j_vec = arrow_to((1, 0), BASIS_I), arrow_to((0, 1), BASIS_J)
        i_lab = MathTex(r"\hat{\imath}", color=BASIS_I, font_size=40).move_to(to_scene(I_SPOT))
        j_lab = MathTex(r"\hat{\jmath}", color=BASIS_J, font_size=40).move_to(to_scene(J_SPOT))
        for lab in (i_lab, j_lab):
            lab.set_stroke(BACKGROUND, width=6, background=True)  # legible over the faint grid
        self.play(GrowArrow(i_vec), GrowArrow(j_vec))
        self.play(Write(i_lab), Write(j_lab))
        self.wait(1.5)

        # Right panel: build the whole stack now so nothing moves later
        mat = Matrix(A.tolist())
        cols = mat.get_columns()
        cols[0].set_color(BASIS_I)
        cols[1].set_color(BASIS_J)
        a_row = VGroup(MathTex("A", "="), mat).arrange(RIGHT, buff=0.2)

        i_map = VGroup(MathTex(r"\hat{\imath}", r"\mapsto"), column(I_IMG, BASIS_I)).arrange(RIGHT, buff=0.2)
        j_map = VGroup(MathTex(r"\hat{\jmath}", r"\mapsto"), column(J_IMG, BASIS_J)).arrange(RIGHT, buff=0.2)
        i_map[0][0].set_color(BASIS_I)
        j_map[0][0].set_color(BASIS_J)
        maps_row = VGroup(i_map, j_map).arrange(RIGHT, buff=0.7)

        insight = Tex(r"Columns of $A$ record\\where ", r"$\hat{\imath}$", r" and ", r"$\hat{\jmath}$", r" land",
                      color=INSIGHT, font_size=40)
        insight[1].set_color(BASIS_I)
        insight[3].set_color(BASIS_J)

        equation_stack(a_row, maps_row, insight, buff=0.6)

        # 4. The matrix, columns colour-matched to the arrows
        self.play(Write(a_row))
        self.wait(1.5)

        # 5. Apply A: grid and arrows move together
        self.play(
            ApplyMatrix(A, grid, about_point=origin),
            Transform(i_vec, arrow_to(I_IMG, BASIS_I)),
            Transform(j_vec, arrow_to(J_IMG, BASIS_J)),
            i_lab.animate.move_to(to_scene(A @ I_SPOT)),
            j_lab.animate.move_to(to_scene(A @ J_SPOT)),
            run_time=3,
        )
        self.wait(2)

        # 6-7. Each landing spot is a column of A
        for mapping, col in ((i_map, cols[0]), (j_map, cols[1])):
            self.play(
                FadeIn(mapping[0]),
                FadeIn(mapping[1].get_brackets()),
                TransformFromCopy(col, mapping[1].get_entries()),
                run_time=1.5,
            )
            self.wait(1.5)

        # 8. The insight
        self.play(Write(insight))
        self.wait(2.5)
