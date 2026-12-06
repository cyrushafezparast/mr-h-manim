"""Layout zones, fit guards, and an automatic layout audit.

Frame is 14.22 x 8 units (x in [-7.11, 7.11], y in [-4, 4]).

    +--------------------------------------------------+  y = 4
    |  title zone (top 1.2 units, titles only)         |
    +--------------------------------------------------+  y = 2.8  CONTENT_TOP
    |  LEFT  x in [-6.5, -0.5]  |  RIGHT x in [0.5, 6.5]|
    |  diagrams                 |  equations            |
    +--------------------------------------------------+  y = -3.6 CONTENT_BOTTOM

Typical use:

    from utils.layout import LessonScene, make_title, place, equation_stack, LEFT_PANEL

    class MyScene(LessonScene):
        def construct(self):
            title = make_title(r"Why $e^{i\\pi} = -1$")
            diagram = place(build_diagram(), LEFT_PANEL)
            eqs = equation_stack(MathTex(...), MathTex(...))   # right panel, top-left aligned

LessonScene audits the layout at every pause and at the end of the scene, printing one line
per problem, each starting with "LAYOUT". It also numbers every step, holds named pauses and
checks pacing: see LessonScene and utils/pacing.py.
"""

import functools
import json
import linecache
import os
import sys
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from manim import (
    DOWN, LEFT, RIGHT, UP, UL,
    CoordinateSystem, DashedLine, DashedVMobject, DecimalNumber, Line, MarkupText, Mobject, Scene,
    SingleStringMathTex, Tex, Text, Transform, VGroup, VMobject, Wait, config,
)

from utils import pacing, timing
from utils.palette import MUTED, TEXT

FRAME_W = config.frame_width    # 14.22
FRAME_H = config.frame_height   # 8.0
SAFE_X = 6.5                    # content stays within |x| <= 6.5
SAFE_Y = 3.6                    # and |y| <= 3.6 (projector-safe margins)
TITLE_ZONE_H = 1.2
CONTENT_TOP = FRAME_H / 2 - TITLE_ZONE_H   # 2.8
CONTENT_BOTTOM = -SAFE_Y                   # -3.6


@dataclass(frozen=True)
class Region:
    x0: float
    x1: float
    y0: float
    y1: float

    @property
    def width(self):
        return self.x1 - self.x0

    @property
    def height(self):
        return self.y1 - self.y0

    @property
    def center(self):
        return np.array([(self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2, 0.0])

    @property
    def top_left(self):
        return np.array([self.x0, self.y1, 0.0])


FULL = Region(-SAFE_X, SAFE_X, CONTENT_BOTTOM, CONTENT_TOP)
LEFT_PANEL = Region(-SAFE_X, -0.5, CONTENT_BOTTOM, CONTENT_TOP)
RIGHT_PANEL = Region(0.5, SAFE_X, CONTENT_BOTTOM, CONTENT_TOP)


# ---------------------------------------------------------------- fit guards

def fit(mob: Mobject, max_width: float | None = None, max_height: float | None = None) -> Mobject:
    """Scale mob DOWN (never up) until it fits max_width x max_height."""
    if max_width is not None and mob.width > max_width:
        mob.scale_to_fit_width(max_width)
    if max_height is not None and mob.height > max_height:
        mob.scale_to_fit_height(max_height)
    return mob


def place(mob: Mobject, region: Region = FULL, anchor: str = "center", buff: float = 0.0) -> Mobject:
    """Fit mob inside region (minus buff) and position it there.

    anchor="center" centres it; anchor="top_left" pins its top-left corner to the region's.
    """
    fit(mob, region.width - 2 * buff, region.height - 2 * buff)
    if anchor == "center":
        mob.move_to(region.center)
    elif anchor == "top_left":
        mob.move_to(region.top_left + np.array([buff, -buff, 0.0]), aligned_edge=UL)
    else:
        raise ValueError(f"unknown anchor {anchor!r}")
    return mob


def equation_stack(*mobs: Mobject, region: Region = RIGHT_PANEL, buff: float = 0.35,
                   top_buff: float = 0.2) -> VGroup:
    """Left-aligned column of equations, fitted into region and pinned to its top-left.

    Build the whole stack first, then reveal lines one at a time (progressive
    disclosure); final positions are fixed up front, so nothing jumps later.
    """
    stack = VGroup(*mobs).arrange(DOWN, aligned_edge=LEFT, buff=buff)
    return place(stack, region, anchor="top_left", buff=top_buff)


def make_title(text: str, font_size: float = 40, color=TEXT) -> VGroup:
    """Section header anchored at the top edge with a subtle rule underneath.

    Returns VGroup(title, rule); both sit entirely inside the 1.2-unit title zone.
    `text` is LaTeX text mode: use $...$ for maths.
    """
    title = Tex(text, font_size=font_size, color=color)
    rule_buff = 0.15
    # Title + gap + rule must end above CONTENT_TOP: 0.4 top buff, 0.05 slack.
    fit(title, max_width=2 * SAFE_X, max_height=TITLE_ZONE_H - 0.4 - rule_buff - 0.05)
    title.to_edge(UP, buff=0.4)
    rule = Line(LEFT, RIGHT, stroke_width=1.5, color=MUTED).set_width(2 * SAFE_X)
    rule.next_to(title, DOWN, buff=rule_buff)
    title.layout_role = "title"
    rule.layout_role = "title"
    return VGroup(title, rule)


# ---------------------------------------------------------------- layout audit

TEXT_TYPES = (SingleStringMathTex, Text, MarkupText, DecimalNumber)  # MathTex/Tex are SingleStringMathTex
OVERLAP_TOL = 0.02   # bounding boxes may touch, not overlap
LINE_CLEARANCE = 0.05  # lines, curves and arrowheads must stay at least this far from text (its glyphs' boxes)


def _visible(m: Mobject) -> bool:
    parts = m.family_members_with_points()
    return any(p.get_fill_opacity() > 0.05 or p.get_stroke_opacity() > 0.05 for p in parts)


def _text_of(m: Mobject) -> str:
    if isinstance(m, SingleStringMathTex):
        s = m.tex_string
    elif isinstance(m, (Text, MarkupText)):
        s = m.text
    elif isinstance(m, DecimalNumber):
        s = str(m.number)
    elif isinstance(m, Line) or m.has_points():
        s = f"{type(m).__name__} {np.round(m.get_start()[:2], 2)}->{np.round(m.get_end()[:2], 2)}"
    else:                                               # a DashedVMobject: only its dashes have points
        s = f"{type(m).__name__} at {np.round(m.get_center()[:2], 2)}"
    return " ".join(s.split())


def _name(m: Mobject) -> str:
    s = _text_of(m)
    return '"' + (s if len(s) <= 40 else s[:37] + "...") + '"'


def _stroked(m: VMobject) -> bool:
    """Whether m's own outline is drawn."""
    return m.get_stroke_width() > 0 and m.get_stroke_opacity() > 0.05


def _collect(mobjects):
    """Outermost text mobjects, and the drawn paths text must keep clear of: Lines and Arrows,
    and any other stroked VMobject (plotted curves, arcs, outlines), except parts of grids and axes."""
    texts, paths = [], []

    def walk(m, in_coords, in_line):
        if getattr(m, "layout_ignore", False):
            return
        if isinstance(m, TEXT_TYPES):
            if _visible(m):
                texts.append(m)
            return
        if not in_coords:
            if isinstance(m, (DashedLine, DashedVMobject)):   # one path, not one per dash
                if not in_line and _visible(m) and not (isinstance(m, Line) and m.get_length() <= 1e-3):
                    paths.append(m)
                return
            if isinstance(m, Line):
                if _visible(m) and m.get_length() > 1e-3:
                    paths.append(m)
            elif isinstance(m, VMobject) and not in_line and m.has_points() and _stroked(m):
                paths.append(m)                          # (a Line's tips are part of the Line)
        for sub in m.submobjects:
            walk(sub, in_coords or isinstance(m, CoordinateSystem), in_line or isinstance(m, Line))

    for m in mobjects:
        walk(m, False, False)
    return texts, paths


_T = np.linspace(0, 1, 7)    # each cubic Bezier piece of a path is tested as 6 straight chords
_BERNSTEIN = np.stack([(1 - _T) ** 3, 3 * (1 - _T) ** 2 * _T, 3 * (1 - _T) * _T ** 2, _T ** 3], axis=1)


def _chords(vm) -> np.ndarray:
    """vm's own path as short straight chords: shape (n, 2, 2), each row (start, end) in xy."""
    n = len(vm.points) // 4
    if n == 0:
        return np.empty((0, 2, 2))
    on = np.einsum("tk,nkd->ntd", _BERNSTEIN, vm.points[:4 * n, :2].reshape(n, 4, 2))
    return np.stack([on[:, :-1], on[:, 1:]], axis=2).reshape(-1, 2, 2)


def _segments(path) -> np.ndarray:
    """A drawn path as straight segments, shape (n, 2, 2)."""
    if isinstance(path, Line):
        # Straight start -> end (DashedLine has no own points), plus the arrowheads, since a wide
        # tip can hit a label the centre line misses.
        segs = [np.array([[path.get_start()[:2], path.get_end()[:2]]])]
        segs += [_chords(p) for tip in path.get_tips() for p in tip.family_members_with_points()]
    elif isinstance(path, DashedVMobject):
        segs = [_chords(dash) for dash in path.family_members_with_points()]
    else:
        segs = [_chords(path)]
    return np.concatenate(segs)


def _crosses(segs: np.ndarray, x0: float, x1: float, y0: float, y1: float) -> bool:
    """Whether any segment passes through the open box x0 < x < x1, y0 < y < y1 (slab test)."""
    lo, hi = np.array([x0, y0]), np.array([x1, y1])
    p, d = segs[:, 0], segs[:, 1] - segs[:, 0]
    with np.errstate(divide="ignore", invalid="ignore"):
        ta, tb = (lo - p) / d, (hi - p) / d
    flat, inside = d == 0, (p > lo) & (p < hi)          # parallel to an axis: in that slab or never
    t_in = np.where(flat, np.where(inside, -np.inf, np.inf), np.minimum(ta, tb))
    t_out = np.where(flat, np.where(inside, np.inf, -np.inf), np.maximum(ta, tb))
    return bool((np.maximum(t_in.max(axis=1), 0) < np.minimum(t_out.min(axis=1), 1)).any())


def _near(segs: np.ndarray, l: float, r: float, b: float, t: float, c: float) -> bool:
    """Whether any segment comes closer than c to the box [l, r] x [b, t] (straight-line distance,
    so a box's corners reach c, not c * sqrt 2). A segment clear of a box is nearest it at one of
    its own ends or at one of the box's corners."""
    if _crosses(segs, l, r, b, t):
        return True
    lo, hi = np.array([l, b]), np.array([r, t])
    ends = segs.reshape(-1, 2)
    if (((ends - np.clip(ends, lo, hi)) ** 2).sum(axis=1) < c * c).any():
        return True
    p, d = segs[:, 0], segs[:, 1] - segs[:, 0]
    dd = (d * d).sum(axis=1)
    rel = np.array([[l, b], [l, t], [r, b], [r, t]])[:, None, :] - p          # (corner, segment, xy)
    u = np.clip((rel * d).sum(axis=2) / np.where(dd > 0, dd, 1.0), 0, 1)
    return bool((((rel - u[..., None] * d) ** 2).sum(axis=2) < c * c).any())


def _glyph_boxes(t) -> list:
    """(left, right, bottom, top) of each visible glyph of text t."""
    out = []
    for g in t.family_members_with_points():
        if g.get_fill_opacity() > 0.05 or g.get_stroke_opacity() > 0.05:
            (gl, gb), (gr, gt) = g.points[:, :2].min(axis=0), g.points[:, :2].max(axis=0)
            out.append((gl, gr, gb, gt))
    return out


def audit_layout(mobjects) -> list[str]:
    """Return a list of layout problems for the given top-level mobjects.

    Checks: text outside the projector-safe area; content text inside the title zone
    (when a title is present); overlapping text; a drawn line or curve (a Line or Arrow,
    shaft or head; a plotted curve, arc, outline or any other stroked path) within
    LINE_CLEARANCE of text. Grids and axes (CoordinateSystem) are exempt from the line
    check: labels on a grid are expected, so give them a background stroke instead.
    Set `mob.layout_ignore = True` to exempt a deliberate exception.
    """
    texts, paths = _collect(mobjects)
    problems = []
    has_title = any(getattr(t, "layout_role", None) == "title" for t in texts)
    # each text's box (left, right, bottom, top), worked out once: it is the slow part
    box = {id(t): (t.get_left()[0], t.get_right()[0], t.get_bottom()[1], t.get_top()[1]) for t in texts}

    for t in texts:
        l, r, b, top = box[id(t)]
        if l < -SAFE_X or r > SAFE_X or b < -SAFE_Y or top > SAFE_Y + 1e-6:
            problems.append(f"outside safe area: {_name(t)} spans x[{l:.2f},{r:.2f}] y[{b:.2f},{top:.2f}]")
        if has_title and getattr(t, "layout_role", None) != "title" and top > CONTENT_TOP + 0.02:
            problems.append(f"in title zone: {_name(t)} top at y={top:.2f} (limit {CONTENT_TOP})")

    for i, a in enumerate(texts):
        al, ar, ab, at = box[id(a)]
        for b in texts[i + 1:]:
            bl, br, bb, bt = box[id(b)]
            dx, dy = min(ar, br) - max(al, bl), min(at, bt) - max(ab, bb)
            if dx > OVERLAP_TOL and dy > OVERLAP_TOL:
                problems.append(f"text overlap: {_name(a)} and {_name(b)} ({dx:.2f} x {dy:.2f})")

    c = LINE_CLEARANCE
    for path in paths:
        segs = _segments(path)
        if not len(segs):
            continue
        (px0, py0), (px1, py1) = segs.min(axis=(0, 1)), segs.max(axis=(0, 1))
        for t in texts:
            l, r, b, top = box[id(t)]
            if not (px1 > l - c and px0 < r + c and py1 > b - c and py0 < top + c):
                continue
            # Near the text's box, then near the ink: a box framing one term of an equation
            # sits inside the equation's box but clear of its glyphs.
            if _near(segs, l, r, b, top, c) and any(_near(segs, *g, c) for g in _glyph_boxes(t)):
                problems.append(f"line within {c} of text: {_name(path)} and {_name(t)}")
    return problems


MAIN_STAGE = "main"   # steps outside any `with self.stage(...)` block


# ---------------------------------------------------------------- where in the scene file

_positions = {}   # code object -> its instructions' source spans


def _scene_file_frames(limit: int) -> list:
    """The innermost `limit` stack frames running code in the scene file being rendered."""
    if not config.input_file:
        return []
    target = os.path.normcase(os.path.abspath(config.input_file))
    out, f = [], sys._getframe(1)
    while f is not None and len(out) < limit:
        if os.path.normcase(os.path.abspath(f.f_code.co_filename)) == target:
            out.append(f)
        f = f.f_back
    return out


def _call_span(f) -> list:
    """[line, end line, column, end column] of the call frame f is making (columns in UTF-8 bytes)."""
    pos = _positions.get(f.f_code)
    if pos is None:
        pos = _positions[f.f_code] = list(f.f_code.co_positions())
    return list(pos[f.f_lasti // 2])


def _call_site() -> dict | None:
    """The scene-file call that led here: its function, its code (whitespace collapsed) and line."""
    frames = _scene_file_frames(1)
    if not frames:
        return None
    f = frames[0]
    l0, l1, c0, c1 = _call_span(f)
    lines = [linecache.getline(f.f_code.co_filename, n).encode("utf-8") for n in range(l0, l1 + 1)]
    if len(lines) == 1:
        code = lines[0][c0:c1]
    else:
        code = lines[0][c0:] + b"".join(lines[1:-1]) + lines[-1][:c1]
    return {"func": f.f_code.co_qualname.replace(".<locals>", ""), "code": " ".join(code.decode("utf-8").split()),
            "line": l0}


def _track_text_sites():
    """Record where each text mobject is made (the scene-file calls that made it), so the tuning
    page can find the string literals to edit. Wraps the text classes' __init__ once per process."""
    for cls in (SingleStringMathTex, Text, MarkupText):
        init = cls.__dict__["__init__"]
        if getattr(init, "_lesson_tracked", False):
            continue

        @functools.wraps(init)
        def wrapped(self, *args, __init=init, **kwargs):
            if "_lesson_src" not in self.__dict__:         # MathTex runs SingleStringMathTex's __init__ too
                self._lesson_src = [_call_span(f) for f in _scene_file_frames(4)]
            __init(self, *args, **kwargs)

        wrapped._lesson_tracked = True
        cls.__init__ = wrapped


class LessonScene(Scene):
    """Scene with a layout audit, a global pace, and named steps and pauses.

        with self.stage("the cut"):          # one storyboard beat
            self.play(Create(cut_line))      # a step: <Scene>/the cut/1
            self.pause("register")           # the pause after it

    Every play() is a step, numbered within its stage. pause(kind) holds the picture after the
    step just played; the kinds (none, tick, register, read, think) and their defaults are in
    utils/pacing.py, and a topic's timing.json can retune them (utils/timing.py). wait(t) still
    works for older scenes: t script seconds, stretched by PACE.

    PACE: every animation plays PACE times slower than the run_time in the code (at PACE
    1, clips run about twice as fast as a class can follow). pause() lengths are
    on-screen seconds and are not stretched. timing.json's "defaults" can set a topic's pace.

    Checks, each problem printed once as a line that render.py collects:
      LAYOUT  at every pause and at the end: text outside the safe area, content text in the
              title zone, overlapping text, a line, curve or arrowhead within 0.05 of text.
      PACING  a step that moves something, followed by another step with no pause between
              (the viewer needs a moment to take a motion in before the next thing
              happens); a clip that doesn't end on a pause. pause("none") marks a
              deliberate chain. A step that animates a ValueTracker is measured by what its
              updaters move on screen, not by the tracker's change of value.
      TIMING  a timing.json entry that no longer matches its step, or matches no step.

    For render.py: saves the frame of every pause except ticks (contact-sheet tiles), and
    writes every step with its timing, and the facts the tuning page needs to recompute that
    timing, to .work/steps/<file>/<quality>/<Scene>.json.
    """

    PACE = 2.0

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _track_text_sites()
        self._stage = MAIN_STAGE
        self._stage_counts = {}
        self._steps = []
        self._pre_extra = []      # wait()s before the first step
        self._frames = 0          # frames written so far, counted as Manim writes them
        self._tiles = 0
        self._read_seen = set()   # text ids on screen at the last read/think pause
        self._appeared = {}       # text id -> on-screen time it appeared
        self._texts = {}          # id(mobject) -> (mobject, text id): held, so ids stay unique
        self._text_info = {}      # text id -> what it says, its reading units, where the code makes it
        self._printed = set()
        self._problems = []       # every problem printed, for the step record
        self._tm = None           # timing.json, loaded at the first step
        self._used = set()

    @property
    def _vtime(self) -> float:
        """On-screen seconds so far."""
        return self._frames / config.frame_rate

    def _timing(self) -> timing.Timing:
        if self._tm is None:
            self._tm = (timing.Timing.for_scene_file(config.input_file, self.PACE) if config.input_file
                        else timing.Timing(None, self.PACE))
            self._consts = self._tm.consts()
            self._pace = self._consts["pace"]
        return self._tm

    # ------------------------------------------------------------ steps and pauses

    @contextmanager
    def stage(self, name: str):
        """Group one storyboard beat's steps: their keys become <Scene>/<name>/<n>."""
        if "/" in name or "|" in name:
            raise ValueError(f"stage names can't contain '/' or '|': {name!r}")
        if self._stage != MAIN_STAGE:
            raise RuntimeError(f"stage {name!r} inside stage {self._stage!r}: stages don't nest")
        self._stage = name
        try:
            yield
        finally:
            self._stage = MAIN_STAGE

    def play(self, *args, subcaption=None, subcaption_duration=None, subcaption_offset=0, **kwargs):
        anims = self.compile_animations(*args, **kwargs)
        tm = self._timing()
        self._close_step()
        n = self._stage_counts[self._stage] = self._stage_counts.get(self._stage, 0) + 1
        key = f"{type(self).__name__}/{self._stage}/{n}"
        step = {"key": key, "stage": self._stage, "n": n, "fingerprint": pacing.fingerprint(anims),
                "site": _call_site()}
        st = tm.settings(type(self).__name__, step)
        self._used |= st["used"]
        for p in st["problems"]:
            self._problem("TIMING", key, p)
        speed = float(st["fields"].get("speed", 1.0))
        base = max((a.run_time for a in anims), default=0.0)
        factor = self._pace / speed                     # the same expression as timing.simulate
        for anim in anims:
            anim.run_time = anim.run_time * factor
        leaves = list(pacing.leaves(anims))
        before = {id(a): pacing.centers(a.mobject) for a in leaves if not isinstance(a, Transform)}
        drivers = {id(a) for a in leaves if pacing.drives_others(a)}     # ValueTrackers and the like
        if drivers:   # what they move on screen: the pieces no animation in this step moves itself
            pieces = pacing.pieces(self.mobjects + self.foreground_mobjects,
                                   {id(m) for a in leaves for m in a.mobject.get_family()})
        on_before = set(self._on_screen())
        start = self._vtime
        frozen = self._play_frames(*anims, subcaption=subcaption, subcaption_duration=subcaption_duration,
                                   subcaption_offset=subcaption_offset)
        on_screen = self._on_screen()
        new = [t for t in on_screen if t not in on_before]
        for t in new:
            self._appeared[t] = self._vtime
        motion = max((pacing.displacement(a, before) for a in leaves if id(a) not in drivers), default=0.0)
        if drivers:
            motion = max(motion, pacing.pieces_moved(pieces, self.mobjects + self.foreground_mobjects))
        step.update({
            "start": start, "anim": self._vtime - start, "base": base, "anim_frozen": frozen, "speed": speed,
            "fields": st["fields"], "source": st["source"], "named": st["named"], "auto": st["auto"],
            "motion": motion, "moves": motion >= pacing.MOTION_MIN,
            "text": " | ".join(self._text_info[t]["text"] for t in new),
            "new_texts": new, "on_screen": on_screen, "static_after": self._static(),
            "code_pause": None, "pause": None, "extra": [],
        })
        self._steps.append(step)

    def pause(self, kind: str, seconds: float | None = None):
        """Hold the picture after the step just played.

        kind: none, tick, register, read or think (utils/pacing.py). seconds, if given,
        replaces the kind's default (on-screen seconds). timing.json can override both.
        """
        if kind not in pacing.KINDS:
            raise ValueError(f"unknown pause kind {kind!r}: use one of {', '.join(pacing.KINDS)}")
        if not self._steps:
            raise RuntimeError("pause() needs a step before it")
        step = self._steps[-1]
        if step["code_pause"] is not None or step["pause"] is not None:
            raise RuntimeError(f"{step['key']} already has a pause")
        step["code_pause"] = {"kind": kind, "seconds": seconds}
        self._hold(step)

    def wait(self, duration=1.0, stop_condition=None, frozen_frame=None):
        """Older API: hold for `duration` script seconds, stretched by PACE. Prefer pause(kind)."""
        self._timing()
        kw = {"stop_condition": stop_condition, "frozen_frame": frozen_frame}
        step = self._steps[-1] if self._steps else None
        if step is not None and step["pause"] is None:
            step["code_pause"] = {"kind": "wait", "wait": duration}
            self._hold(step, **kw)
            return
        # A second wait() after a step's pause, or one before any step: not a step's pause, but
        # recorded so the timeline can stretch it with the pace.
        seconds, start = duration * self._pace, self._vtime
        frozen = self._static()
        if seconds > 0:
            self._audit(f"{step['key']} wait" if step else "wait before any step", step and step["key"])
            self._save_hold()
            frozen = self._play_frames(Wait(run_time=seconds, **kw))
        (step["extra"] if step else self._pre_extra).append(
            {"wait": duration, "frozen": frozen, "start": start, "dur": self._vtime - start})

    def _hold(self, step, **wait_kwargs):
        """The step's pause: the code's, as timing.json changes it (timing.pause_of)."""
        kind, seconds, set_by = timing.pause_of(step, step["fields"], self._pace)
        units = None
        if kind in ("read", "think"):
            need, units = self._reading_time(step)
            self._read_seen = set(step["on_screen"])
            if seconds is None:
                seconds = timing.default_seconds(kind, need, self._consts)
        elif seconds is None:
            seconds = timing.default_seconds(kind, 0.0, self._consts)
        start = self._vtime
        step["pause"] = {"kind": kind, "seconds": seconds, "set_by": set_by, "units": units, "start": start,
                         "dur": 0.0}
        if seconds <= 0:
            return
        self._audit(f"{step['key']} {kind}", step["key"])
        if kind != "tick":
            self._save_hold()
        step["pause"]["frozen"] = self._play_frames(Wait(run_time=seconds, **wait_kwargs))
        step["pause"]["dur"] = self._vtime - start

    def _close_step(self, end: bool = False):
        """Before the next step (or at the end): add a pause timing.json asks for, then check pacing."""
        prev = self._steps[-1] if self._steps else None
        if prev is None or prev["pause"] is not None:
            return
        if "pause" in prev["fields"] or "seconds" in prev["fields"]:
            self._hold(prev)
        elif end:
            self._problem("PACING", prev["key"], timing.PACING_END)
        elif prev["moves"]:
            self._problem("PACING", prev["key"], timing.pacing_motion(prev))

    def _play_frames(self, *anims, **kwargs) -> bool:
        """Scene.play, without PACE or step bookkeeping, counting the frames it writes. Returns
        whether Manim wrote it as a frozen frame (a static wait)."""
        super().play(*anims, **kwargs)
        frozen = self.is_current_animation_frozen_frame()
        self._frames += pacing.frames(self.duration, config.frame_rate, frozen)
        return frozen

    def _static(self) -> bool:
        """Whether a wait() here would be a frozen frame (Manim's Scene.should_update_mobjects)."""
        return not (self.always_update_mobjects or self.updaters
                    or any(m.has_time_based_updater() for m in self.get_mobject_family_members()))

    def _on_screen(self) -> list[int]:
        """Ids of the text on screen now (outermost text mobjects, as the layout audit sees them)."""
        ids = []
        for t in _collect(self.mobjects)[0]:
            entry = self._texts.get(id(t))
            if entry is None:
                k = len(self._texts) + 1
                self._texts[id(t)] = entry = (t, k)
                self._text_info[k] = {"text": _text_of(t), "units": pacing.reading_units(t),
                                      "class": type(t).__name__, "src": t.__dict__.get("_lesson_src", [])}
            ids.append(entry[1])
        return ids

    def _reading_time(self, step) -> tuple[float, int]:
        """(seconds, words + symbols) to read the text that appeared since the last read or think pause."""
        now = self._vtime
        unread = [(self._appeared.get(t, now), self._text_info[t]["units"])
                  for t in step["on_screen"] if t not in self._read_seen]
        return pacing.read_seconds(unread, now, self._consts)

    # ------------------------------------------------------------ checks and records

    def _problem(self, kind: str, where: str, msg: str):
        if (kind, where, msg) not in self._printed:
            self._printed.add((kind, where, msg))
            self._problems.append({"type": kind, "key": where, "msg": msg})
            print(f"{kind} [{type(self).__name__} @ {where}] {msg}", flush=True)

    def _audit(self, where: str, key: str | None = None):
        for p in audit_layout(self.mobjects):
            if ("LAYOUT", p) not in self._printed:        # once per problem, at the first pause showing it
                self._printed.add(("LAYOUT", p))
                self._problems.append({"type": "LAYOUT", "key": key, "msg": p})
                print(f"LAYOUT [{type(self).__name__} @ {where}] {p}", flush=True)

    def _save_hold(self):
        """For render.py sheet: save the frame this pause holds, named <tile>_<seconds>.png.

        Redraws the current state rather than copying the camera's last frame, which is
        stale when Manim reused a cached animation instead of drawing it.
        """
        self._tiles += 1
        out = os.environ.get("LESSON_HOLDS_DIR")
        if not out or config.save_last_frame:
            return
        from PIL import Image
        cam = self.renderer.camera
        cam.reset()
        cam.capture_mobjects(self.mobjects + [m for m in self.foreground_mobjects if m not in self.mobjects])
        Image.fromarray(cam.pixel_array).convert("RGB").save(Path(out) / f"{self._tiles:03d}_{self._vtime:.2f}.png")

    @staticmethod
    def _section_render() -> bool:
        """`manim -n a,b` renders some steps and ends the scene early: its record would be truncated."""
        return config.from_animation_number > 0 or config.upto_animation_number not in (-1, float("inf"))

    def _write_steps(self):
        if config.save_last_frame or not config.input_file or self._section_render():
            return
        src = Path(config.input_file)
        name = type(self).__name__
        data = {
            "scene": name, "fps": config.frame_rate, "code_pace": self.PACE, "pace": self._pace,
            "consts": self._consts, "duration": self._vtime,
            "code_hash": timing.clip_hash(src, name), "utils_hash": timing.utils_hash(),
            "texts": self._text_info, "pre_extra": self._pre_extra, "steps": self._steps,
            "problems": self._problems,
        }
        data = json.loads(json.dumps(data))                # as it will be read back (int keys become str)
        why = timing.disagreement(data, timing.simulate(data, self._timing()))
        if why:                                            # a bug in timing.simulate, not in the scene
            print(f"WARNING the tuning page's timeline disagrees with this render ({why}): "
                  "its instant preview will be off for this clip", flush=True)
        out = Path(config.get_dir("media_dir")) / "steps" / src.stem / f"{config.pixel_height}p{round(config.frame_rate)}"
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{name}.json").write_text(json.dumps(data, indent=1), encoding="utf-8")

    def tear_down(self):
        self._timing()
        self._close_step(end=True)
        self._audit("end")
        if not self._section_render():
            keys = {s["key"]: s["fingerprint"] for s in self._steps}
            for o in self._tm.orphans(type(self).__name__, self._used, keys):
                if o["now"] is None and o["section"] != "auto":   # changed steps were reported at the step
                    self._problem("TIMING", o["id"], o["msg"])
                elif o["section"] == "auto":
                    self._problem("TIMING", o["id"].split("|")[0], o["msg"])
        self._write_steps()
        super().tear_down()
