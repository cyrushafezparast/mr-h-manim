"""utils/pacing.py: pause kinds and their defaults, the reading-time rule, frame counting and
step fingerprints. No Manim import: reading_units() and displacement() need real mobjects and
are left to the renders."""

import unittest

from utils import pacing, timing


class PauseKinds(unittest.TestCase):
    def test_the_five_kinds(self):
        self.assertEqual(pacing.KINDS, ("none", "tick", "register", "read", "think"))

    def test_documented_defaults(self):
        # CLAUDE.md quotes these numbers: change both together.
        self.assertEqual(pacing.TICK, 0.3)
        self.assertEqual(pacing.REGISTER, 1.0)
        self.assertEqual(pacing.THINK, 4.0)
        self.assertEqual(pacing.READ_MIN, 2.0)
        self.assertEqual(pacing.DEFAULTS, {"tick": 0.3, "register": 1.0, "think": 4.0,
                                           "read_base": 0.4, "read_per_unit": 0.2, "read_min": 2.0})

    def test_each_kind_default_length(self):
        c = pacing.DEFAULTS
        self.assertEqual(timing.default_seconds("none", 9.0, c), 0.0)
        self.assertEqual(timing.default_seconds("tick", 9.0, c), 0.3)
        self.assertEqual(timing.default_seconds("register", 9.0, c), 1.0)
        self.assertEqual(timing.default_seconds("read", 2.7, c), 2.7)          # read: the reading time
        self.assertEqual(timing.default_seconds("think", 2.7, c), 4.0)         # think: at least THINK
        self.assertEqual(timing.default_seconds("think", 6.5, c), 6.5)         # ... or the reading time

    def test_every_kind_has_a_default(self):
        for kind in pacing.KINDS:
            with self.subTest(kind=kind):
                self.assertGreaterEqual(timing.default_seconds(kind, 0.0, pacing.DEFAULTS), 0.0)


class ReadingUnits(unittest.TestCase):
    """How much there is to read: words in text, symbols in maths."""

    def test_words(self):
        self.assertEqual(pacing._text_units("How many ways can we fill the boxes?"), 8)
        self.assertEqual(pacing._text_units("don't stop"), 2)                   # one word with an apostrophe
        self.assertEqual(pacing._text_units("3 particles, 2 boxes"), 4)         # numbers are words
        self.assertEqual(pacing._text_units(r"\textbf{Key} idea"), 2)           # commands dropped, arguments read

    def test_maths_symbols(self):
        self.assertEqual(pacing._math_units("n_1 = 2"), 4)                      # n, 1, =, 2
        self.assertEqual(pacing._math_units("12 + 345"), 3)                     # a number is one symbol
        self.assertEqual(pacing._math_units(r"\frac{a}{b}"), 3)                 # listed operators count
        self.assertEqual(pacing._math_units(r"a \times b"), 3)
        self.assertEqual(pacing._math_units(r"\cdots"), 1)
        self.assertEqual(pacing._math_units(r"\top"), 0)                        # \to inside \top doesn't count
        self.assertEqual(pacing._math_units(r"x \, \\ y"), 2)                   # spacing and line breaks don't

    def test_greek_letters_are_symbols(self):
        for cmd in (r"\delta", r"\varepsilon", r"\pi", r"\varphi", r"\theta", r"\lambda", r"\Delta", r"\Omega"):
            with self.subTest(cmd=cmd):
                self.assertEqual(pacing._math_units(cmd), 1)
        self.assertEqual(pacing._math_units(r"A\vec{x} = \lambda\vec{x}"), 5)  # A, x, =, lambda, x

    def test_symbol_commands_count_like_the_symbols_they_draw(self):
        self.assertEqual(pacing._math_units(r"x \le 1"), pacing._math_units(r"x \leq 1"))
        self.assertEqual(pacing._math_units(r"x \ge 1"), pacing._math_units(r"x \geq 1"))
        self.assertEqual(pacing._math_units(r"\tfrac{a}{b}"), pacing._math_units(r"\frac{a}{b}"))
        for cmd in (r"\iint", r"\infty", r"\circ", r"\mapsto", r"\sim", r"\partial", r"\imath", r"\sqrt"):
            with self.subTest(cmd=cmd):
                self.assertEqual(pacing._math_units(cmd), 1)
        self.assertEqual(pacing._math_units(r"\tan^{-1}(1/\varepsilon)"), 6)    # tan, -, 1, 1, /, epsilon

    def test_formatting_commands_do_not_count(self):
        self.assertEqual(pacing._math_units(r"\hat{\imath}"), 1)
        self.assertEqual(pacing._math_units(r"\left( x \right)"), 1)            # \le is not \left
        self.assertEqual(pacing._math_units(r"\Big( x \Big)"), 1)
        self.assertEqual(pacing._math_units(r"\mathrm{d}x"), 2)
        self.assertEqual(pacing._math_units(r"\sum\limits_{i=1}^{n}"), 5)       # \lim is not \limits
        self.assertEqual(pacing._math_units(r"\int \quad \infty"), 2)           # \in is not \int, nor \inf \infty

    def test_accents_and_fonts_count_their_letters(self):
        self.assertEqual(pacing._math_units(r"\hat{x}"), 1)
        self.assertEqual(pacing._math_units(r"\vec{v} + \vec{w}"), 3)
        self.assertEqual(pacing._math_units(r"\mathrm{P}_n"), 2)
        self.assertEqual(pacing._math_units(r"\mathbf{AB}"), 2)                 # a maths font: symbols, not a word

    def test_text_inside_maths_is_read_as_words(self):
        self.assertEqual(pacing._math_units(r"\text{so}\quad x"), 2)
        self.assertEqual(pacing._math_units(r"\iint_{\text{strip}} f\,dA"), 5)  # iint, strip, f, d, A
        self.assertEqual(pacing._math_units(r"\text{, the corner's angle}"), 3)
        self.assertEqual(pacing._math_units(r"\text{for all } n \geq 3"), 5)
        self.assertEqual(pacing._math_units(r"\operatorname{Var}(X)"), 2)
        self.assertEqual(pacing._math_units(r"\textbf{a {b} c} + \text{set \{1\}}"), 6)  # a b c, +, set 1
        self.assertEqual(pacing._math_units(r"\text{\textbf{bold} move}"), 2)    # nested: read once
        self.assertEqual(pacing._math_units(r"x + \text{never closed"), 4)       # x, +, never, closed

    def test_words_in_any_alphabet(self):
        self.assertEqual(pacing._text_units("π is about 3"), 4)
        self.assertEqual(pacing._text_units("α and β"), 3)
        self.assertEqual(pacing._text_units("café"), 1)
        self.assertEqual(pacing._text_units("the corner’s angle"), 3)

    def test_an_iterated_integral(self):
        # int, y, =, delta, 1, int, x, =, epsilon, 1, f, d, x, d, y
        self.assertEqual(pacing._math_units(r"\int_{y=\delta}^{1}\int_{x=\varepsilon}^{1} f\,dx\,dy"), 15)


class ReadingTime(unittest.TestCase):
    """read_seconds: serial reading, each text no earlier than it appeared, at least READ_MIN."""

    def test_nothing_to_read_gets_the_minimum(self):
        self.assertEqual(pacing.read_seconds([], 5.0), (2.0, 0))

    def test_a_caption_that_just_appeared_gets_its_full_time(self):
        secs, units = pacing.read_seconds([(10.0, 10)], 10.0)
        self.assertAlmostEqual(secs, 0.4 + 0.2 * 10)
        self.assertEqual(units, 10)

    def test_labels_are_not_reading(self):
        self.assertEqual(pacing.read_seconds([(10.0, 2)], 10.0), (2.0, 0))     # below READ_MIN_UNITS
        secs, units = pacing.read_seconds([(10.0, 2), (10.0, 20)], 10.0)
        self.assertAlmostEqual(secs, 0.4 + 0.2 * 20)
        self.assertEqual(units, 20)
        self.assertEqual(pacing.read_seconds([(10.0, 3)], 10.0)[1], 3)         # 3 units already counts

    def test_texts_are_read_one_after_another(self):
        secs, units = pacing.read_seconds([(0.0, 10), (0.0, 10)], 0.0)
        self.assertAlmostEqual(secs, 2 * (0.4 + 0.2 * 10))
        self.assertEqual(units, 20)

    def test_reading_starts_no_earlier_than_the_text_appears(self):
        # The first is read by 2.4 s; the second appears at 5 s and takes 2.4 s from then.
        secs, _ = pacing.read_seconds([(0.0, 10), (5.0, 10)], 5.0)
        self.assertAlmostEqual(secs, 2.4)

    def test_text_on_screen_earlier_is_partly_read(self):
        secs, _ = pacing.read_seconds([(0.0, 20)], 1.0)                        # 4.4 s to read, 1 s gone
        self.assertAlmostEqual(secs, 3.4)
        self.assertEqual(pacing.read_seconds([(0.0, 20)], 30.0)[0], 2.0)       # long read: the minimum

    def test_order_given_does_not_matter(self):
        a = pacing.read_seconds([(0.0, 10), (5.0, 6), (1.0, 12)], 5.0)
        b = pacing.read_seconds([(5.0, 6), (1.0, 12), (0.0, 10)], 5.0)
        self.assertEqual(a, b)

    def test_a_video_can_change_the_rule(self):
        consts = {"read_base": 1.0, "read_per_unit": 0.5, "read_min": 0.0}
        self.assertEqual(pacing.read_seconds([(0.0, 4)], 0.0, consts), (3.0, 4))
        self.assertEqual(pacing.read_seconds([], 0.0, consts), (0.0, 0))


class Frames(unittest.TestCase):
    """frames(): a static wait floors, an animation counts np.arange steps (rounds up)."""

    def test_exact_lengths_agree(self):
        self.assertEqual(pacing.frames(1.0, 16, True), 16)
        self.assertEqual(pacing.frames(1.0, 16, False), 16)

    def test_a_static_wait_floors_an_animation_rounds_up(self):
        self.assertEqual(pacing.frames(1.01, 16, True), 16)
        self.assertEqual(pacing.frames(1.01, 16, False), 17)

    def test_zero(self):
        self.assertEqual(pacing.frames(0.0, 15, True), 0)
        self.assertEqual(pacing.frames(0.0, 15, False), 0)


def _anim(name, mob=None, subs=None):
    """A stand-in animation: fingerprints use only class names, .mobject and .animations."""
    a = type(name, (), {})()
    if mob is not None:
        a.mobject = type(mob, (), {})()
    if subs is not None:
        a.animations = subs
    return a


class Fingerprints(unittest.TestCase):
    def test_runs_of_the_same_animation_are_counted(self):
        anims = [_anim("Create", "Line")] + [_anim("Create", "VGroup") for _ in range(6)]
        self.assertEqual(pacing.fingerprint(anims), "Create(Line) Create(VGroup)x6")

    def test_only_neighbours_merge(self):
        anims = [_anim("FadeIn", "Tex"), _anim("FadeOut", "Tex"), _anim("FadeIn", "Tex")]
        self.assertEqual(pacing.fingerprint(anims), "FadeIn(Tex) FadeOut(Tex) FadeIn(Tex)")

    def test_groups_show_their_contents(self):
        group = _anim("LaggedStart", "VGroup", subs=[_anim("FadeIn", "VGroup") for _ in range(3)])
        anims = [_anim("Create", "RoundedRectangle"), _anim("Create", "RoundedRectangle"), group]
        self.assertEqual(pacing.fingerprint(anims), "Create(RoundedRectangle)x2 LaggedStart[FadeIn(VGroup)x3]")

    def test_dot_animate_is_named_animate(self):
        self.assertEqual(pacing.fingerprint([_anim("_MethodAnimation", "Square")]), "animate(Square)")

    def test_no_mobject(self):
        self.assertEqual(pacing.fingerprint([_anim("Wait")]), "Wait")

    def test_leaves_flattens_nested_groups(self):
        a, b, c = _anim("A", "M"), _anim("B", "M"), _anim("C", "M")
        nested = _anim("AnimationGroup", subs=[a, _anim("Succession", subs=[b, c])])
        self.assertEqual(list(pacing.leaves([nested])), [a, b, c])


if __name__ == "__main__":
    unittest.main()
