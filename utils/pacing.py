"""Pacing vocabulary for LessonScene: steps, stages, pause kinds and timing overrides.

  step   one self.play(...) call: an animation, plus the pause after it (if any).
  stage  a named group of steps, one per storyboard beat:  with self.stage("the cut"): ...
  pause  self.pause(kind) holds the picture after the step just played.

Pause kinds, in on-screen seconds (PACE stretches animations, not pauses):

  none      0          deliberately chained: the next step starts at once
  tick      TICK       between repeated small steps (flicking through candidates)
  register  REGISTER   after something moves: time to take it in before anything else happens
  read      long enough to read the text that appeared since the last read or think pause.
            The viewer reads each new text in the order it appeared, starting no earlier than it
            appeared: READ_BASE to find it plus READ_PER_UNIT per word or maths symbol. Text that
            was on screen during earlier animations is partly read already; a caption that
            appears just before the pause gets its full time. At least READ_MIN.
  think     the longer of THINK and the read time: a question posed, a key result, a clip's end

Changing a default here retunes every pause of that kind in every clip. One video's defaults
(and per-step speeds and pauses, and groups of steps) live in the video's timing.json:
utils/timing.py describes its format, and `render.py tune` edits it on a page.
"""

import re

import numpy as np

KINDS = ("none", "tick", "register", "read", "think")

TICK = 0.3
REGISTER = 1.0
READ_BASE = 0.4          # per piece of text: finding it
READ_PER_UNIT = 0.2      # about 300 words a minute
READ_MIN = 2.0
THINK = 4.0

# The defaults a video's timing.json can change (its "defaults" section); pace is LessonScene.PACE.
DEFAULTS = {"tick": TICK, "register": REGISTER, "think": THINK,
            "read_base": READ_BASE, "read_per_unit": READ_PER_UNIT, "read_min": READ_MIN}

READ_MIN_UNITS = 3       # shorter text (a particle's letter, a single number, "box 1") is a label, not reading
MOTION_MIN = 0.3         # frame units; smaller shifts (a caption sliding in) don't count as moving


# ---------------------------------------------------------------- reading length

# Commands that are a symbol to read, one unit each: they look different in the code from x or +, but
# a viewer reads \delta like d. Any other command (\vec, \hat, \mathrm, \left, \Big, \quad, \limits,
# ...) is formatting: it counts nothing, and its argument is read instead. Text inside maths
# (\text{strip}, \operatorname{Var}) is read as words, not letter by letter.
_SYMBOLS = """
    alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi
    pi varpi rho varrho sigma varsigma tau upsilon phi varphi chi psi omega
    Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega ell hbar imath jmath
    times div cdot cdots ldots vdots pm mp circ infty partial nabla
    frac tfrac dfrac sqrt prod sum int iint iiint oint
    to mapsto Rightarrow Longrightarrow Leftrightarrow iff implies
    neq ne leq le geq ge approx sim simeq equiv propto in notin subset subseteq
    sin cos tan sec csc cot sinh cosh tanh arcsin arccos arctan exp log ln lim max min det
"""
_MATH_OPS = "|".join(_SYMBOLS.split())
_COMMAND = r"\\[A-Za-z]+|\\."
_TEXT_IN_MATH = re.compile(r"\\(?:text|textrm|textbf|textit|textsf|texttt|textnormal|mbox|operatorname\*?)\s*\{")


def _text_units(s: str) -> int:
    """Words (any alphabet, so π is a word too) and numbers."""
    return len(re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?|\d+", re.sub(_COMMAND, " ", s)))


def _text_groups(s: str) -> tuple[str, list[str]]:
    """Maths without its \\text{...} groups, and what those groups say."""
    rest, texts, i = [], [], 0
    for m in _TEXT_IN_MATH.finditer(s):
        if m.start() < i:                             # inside the group just taken out
            continue
        depth, j = 1, m.end()
        while j < len(s) and depth:
            if s[j] == "\\":
                j += 2                                # \{ \} \\ don't open or close it
                continue
            depth += {"{": 1, "}": -1}.get(s[j], 0)
            j += 1
        rest.append(s[i:m.start()])
        texts.append(s[m.end():j - 1 if depth == 0 else len(s)])
        i = j
    rest.append(s[i:])
    return " ".join(rest), texts


def _math_units(s: str) -> int:
    s, texts = _text_groups(s)
    ops = len(re.findall(rf"\\(?:{_MATH_OPS})(?![A-Za-z])", s))
    return (ops + len(re.findall(r"[A-Za-z]|\d+|[=+\-/<>]", re.sub(_COMMAND, " ", s)))
            + sum(_text_units(t) for t in texts))


def reading_units(mob) -> int:
    """Words plus maths symbols in a text mobject: how much there is to read."""
    from manim import Tex
    if isinstance(mob, Tex):                          # text mode with $...$ maths
        parts = mob.tex_string.split("$")
        return sum(_math_units(p) if i % 2 else _text_units(p) for i, p in enumerate(parts))
    if hasattr(mob, "tex_string"):                    # MathTex: all maths
        return _math_units(mob.tex_string)
    if hasattr(mob, "text"):                          # Text, MarkupText
        return _text_units(mob.text)
    return 1                                          # DecimalNumber


def read_seconds(texts, now: float, consts: dict | None = None) -> tuple[float, int]:
    """(pause seconds, words + symbols counted) for unread texts given as (appeared_at, units).

    Serial reading: each text is read after the previous one, and not before it appeared.
    consts: a video's timing.json "defaults" may change read_base, read_per_unit, read_min.
    """
    c = {**DEFAULTS, **(consts or {})}
    done, total = 0.0, 0
    for appeared, units in sorted(texts):
        if units < READ_MIN_UNITS:
            continue
        done = max(done, appeared) + c["read_base"] + c["read_per_unit"] * units
        total += units
    return max(c["read_min"], done - now), total


# ---------------------------------------------------------------- motion

def leaves(anims):
    """The animations inside groups (AnimationGroup, LaggedStart, Succession), flattened."""
    for a in anims:
        subs = getattr(a, "animations", None)
        if subs is not None:
            yield from leaves(subs)
        else:
            yield a


def centers(m) -> list:
    """Centre of m and of each direct submobject that has points."""
    if m is None or not m.family_members_with_points():
        return []
    return [m.get_center()] + [s.get_center() for s in m.submobjects if s.family_members_with_points()]


def displacement(anim, before: dict) -> float:
    """How far something already on screen moved in this animation (0 for things appearing).

    Transforms are measured from where they start to where they end, which also covers
    removers that travel (FadeOut with target_position) and swaps (the parts trade places
    while the group's centre stays put). Other animations compare the mobject before and
    after the play.
    """
    from manim import Transform, Wait
    if anim.is_introducer() or isinstance(anim, Wait):
        return 0.0
    if isinstance(anim, Transform) and hasattr(anim, "target_copy"):
        a, b = centers(anim.starting_mobject), centers(anim.target_copy)
    else:
        a, b = before.get(id(anim), []), centers(anim.mobject)
    if not a or not b:
        return 0.0
    pairs = list(zip(a, b)) if len(a) == len(b) else [(a[0], b[0])]
    return float(max(np.linalg.norm(p - q) for p, q in pairs))


def _drawn(m) -> bool:
    from manim import VMobject
    from manim.mobject.types.image_mobject import AbstractImageMobject
    from manim.mobject.types.point_cloud_mobject import PMobject
    return isinstance(m, (VMobject, AbstractImageMobject, PMobject))


def drives_others(anim) -> bool:
    """Whether anim changes something that draws nothing itself, such as a ValueTracker. What the
    viewer sees move is whatever follows it through updaters (always_redraw, add_updater), so
    measure that with pieces() and pieces_moved(), not displacement(): a tracker's own change
    of value is in its own units (seconds, radians), not on screen."""
    from manim import Wait
    return not isinstance(anim, Wait) and not any(_drawn(m) for m in anim.mobject.get_family())


def _box(m):
    """(lower-left, upper-right) corners of m's own points, if m is drawn and visible; else None.
    A piece shrunk to a single point draws nothing."""
    from manim import VMobject
    if not _drawn(m) or not len(m.points):
        return None
    if isinstance(m, VMobject) and not (m.get_fill_opacity() > 0.05 or
                                        (m.get_stroke_opacity() > 0.05 and m.get_stroke_width() > 0)):
        return None
    xy = m.points[:, :2]
    lo, hi = xy.min(axis=0), xy.max(axis=0)
    return (lo, hi) if (hi - lo).max() > 1e-6 else None


def pieces(mobjects, skip: set) -> dict:
    """id -> (piece, its box) for every visible piece of the picture whose id isn't in skip."""
    out = {}
    for top in mobjects:
        for m in top.get_family():
            if id(m) not in skip:
                box = _box(m)
                if box is not None:
                    out[id(m)] = (m, box)
    return out


def pieces_moved(before: dict, mobjects) -> float:
    """How far the pieces in `before` that are still visible moved: the largest shift of a
    corner of a piece's box, so a line that swings or stretches counts, not only one that slides.
    Appearing and vanishing are not motion: a piece hidden before or after isn't compared (when
    an always_redraw group loses a part, Manim shrinks the part to a point at the origin). Nor
    are pieces made afresh every frame (a DecimalNumber's digits): a number changing is not motion."""
    now = {id(m) for top in mobjects for m in top.get_family()}
    best = 0.0
    for k, (m, (lo, hi)) in before.items():
        box = _box(m) if k in now else None        # `before` holds m, so its id can't be reused
        if box is not None:
            best = max(best, float(np.linalg.norm(box[0] - lo)), float(np.linalg.norm(box[1] - hi)))
    return best


# ---------------------------------------------------------------- fingerprints

_GROUPS = ("AnimationGroup", "LaggedStart", "LaggedStartMap", "Succession")


def _anim_name(a) -> str:
    n = type(a).__name__
    if n == "_MethodAnimation":
        n = "animate"
    if n in _GROUPS:
        return f"{n}[{_run_length([_anim_name(s) for s in a.animations])}]"
    m = getattr(a, "mobject", None)
    return f"{n}({type(m).__name__})" if m is not None else n


def _run_length(names) -> str:
    out = []
    for n in names:
        if out and out[-1][0] == n:
            out[-1][1] += 1
        else:
            out.append([n, 1])
    return " ".join(n if k == 1 else f"{n}x{k}" for n, k in out)


def fingerprint(anims) -> str:
    """What a step plays, e.g. "Create(Line) Create(VGroup)x6". Overrides check it still matches."""
    return _run_length([_anim_name(a) for a in anims])


def frames(duration: float, fps: float, frozen: bool) -> int:
    """Frames Manim writes for one play: a static wait floors, an animation steps through
    np.arange (the same expressions as manim's renderer, so step times match the video)."""
    if frozen:
        return int(duration / (1 / fps))
    return len(np.arange(0, duration, 1 / fps))
