"""Semantic colour palette.

Scenes colour things by ROLE, never by raw hex. The same role keeps the same colour
in the diagram and in the MathTex token that names it, so students can match symbol
to picture by colour alone.

    from utils.palette import INPUT, OUTPUT
    eq = MathTex(r"A", r"\\vec{x}", r"=", r"\\lambda", r"\\vec{x}")
    eq[1].set_color(INPUT); eq[4].set_color(INPUT); eq[3].set_color(INSIGHT)
"""

from manim import ManimColor

BACKGROUND = ManimColor("#1C1C1C")  # set globally in manim.cfg; kept here for background strokes/rects

INPUT = ManimColor("#58C4DD")      # primary input / independent variable: x, v, psi
OUTPUT = ManimColor("#83C167")     # transformed output / operator: A, T(v), H-hat
INSIGHT = ManimColor("#FFFF00")    # key insight, eigenvalue, conserved quantity
ERROR = ManimColor("#FC6255")      # counterexample, error, perturbation: Delta x, epsilon
AUXILIARY = ManimColor("#9A72AC")  # secondary structure: construction lines, helper shapes

TEXT = ManimColor("#FFFFFF")       # default body text and neutral symbols
MUTED = ManimColor("#7A7A7A")      # separators, faint grids, de-emphasised annotations

# Contrast on BACKGROUND (WCAG ratio): INPUT 8.4, OUTPUT 7.9, ERROR 5.7, AUXILIARY 4.4.
# AUXILIARY is below 4.5: fine for lines and shapes, too weak for small text on a projector.

# 3Blue1Brown basis-vector convention (linear algebra only): i-hat green, j-hat red.
# This deliberately reuses OUTPUT and ERROR, so in these scenes red means j-hat, not "error".
BASIS_I = OUTPUT
BASIS_J = ERROR
