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
