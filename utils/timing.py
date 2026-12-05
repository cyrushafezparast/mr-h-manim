"""A video's timing.json, and the timeline it gives each clip.

LessonScene uses this while rendering, and the tuning page (render.py tune) uses it for its
instant preview, so the two compute the same timeline. No Manim import: the page's server
loads it without Manim.

A video's timing.json (beside its scene file), every section optional:

  {
    "defaults":    {"pace": 2.0, "register": 1.2, "read_per_unit": 0.25},
    "auto_groups": true,
    "steps":  {"LineUpThenCut/the cut/2": {"speed": 1.5, "expect": "Create(Line) Create(VGroup)x6",
                                           "why": "the cut lines should be quicker"}},
    "groups": {"letter change": {"members": {"LineUpThenCut/3 x 2 x 1/1": "FadeIn(VGroup)"},
                                 "speed": 1.2, "pause": "tick"}},
    "auto":   {"LineUpThenCut|LineUpThenCut.construct|self.play(...)": {"name": "flick", "speed": 0.8}}
  }

defaults     this video's pause lengths and reading model (the keys of utils/pacing.py DEFAULTS),
             and "pace" (LessonScene.PACE: animations play pace times slower than their run_time).
auto_groups  false switches automatic groups off.
steps        one step, keyed "<Scene>/<stage>/<n>".
groups       named groups. members maps each step key to its fingerprint.
auto         automatic groups: the steps one piece of code plays within one clip (a play() in a
             loop, or in a helper called more than once). Id "<Scene>|<function>|<code of the play() call>".
             "name" renames one for display. Edit that code and the group's settings no longer match
             (reported, not applied).

Settings, in any of those: speed (1.5 = 1.5x faster), pause (a kind: changes the step's pause, or
adds one where the code has none; "none" removes it), seconds (the pause length). A group sets
only the fields it has. "why" is free text, ignored.

Fingerprints (a step entry's "expect", a named group's member values) say what the step played when the entry was
written. If the step has changed since, the entry is reported (a TIMING line) and not applied,
instead of landing on whatever step now has that number.

Which applies to a step: its own "steps" entry (the step is then detached from any group: the
fields the entry lacks come from the code), else its named group, else its automatic group, else
the code.
"""

import ast
import hashlib
import json
from pathlib import Path

from utils import pacing
from utils.paths import ROOT, WORK

FIELDS = ("speed", "pause", "seconds")
SECTIONS = ("defaults", "auto_groups", "steps", "groups", "auto")
PAUSE_KINDS = pacing.KINDS


# ---------------------------------------------------------------- loading

def normalise(data: dict | None) -> dict:
    """timing.json in full shape. An older file (step keys at the top level) reads as its "steps"."""
    data = dict(data or {})
    legacy = {k: v for k, v in data.items() if k not in SECTIONS}
    return {
        "defaults": dict(data.get("defaults") or {}),
        "auto_groups": bool(data.get("auto_groups", True)),
        "steps": {**legacy, **(data.get("steps") or {})},
        "groups": dict(data.get("groups") or {}),
        "auto": dict(data.get("auto") or {}),
    }


def timing_path(scene_file: Path) -> Path:
    return Path(scene_file).parent / "timing.json"


def read_timing(scene_file: Path) -> dict:
    path = timing_path(scene_file)
    return normalise(json.loads(path.read_text(encoding="utf-8")) if path.exists() else {})


def auto_id(scene: str, step: dict) -> str:
    site = step.get("site") or {}
    return f"{scene}|{site.get('func', '?')}|{site.get('code', '?')}"


def _invalid(entry: dict) -> str | None:
    if "pause" in entry and entry["pause"] not in PAUSE_KINDS:
        return f"unknown pause kind {entry['pause']!r}"
    for f in ("speed", "seconds"):
        if f in entry:
            try:
                v = float(entry[f])
            except (TypeError, ValueError):
                return f"{f} {entry[f]!r} is not a number"
            if v < 0 or (f == "speed" and v == 0):
                return f"{f} {entry[f]!r} is out of range"
    return None


class Timing:
    """timing.json for one video: which settings apply to each step."""

    def __init__(self, data: dict | None = None, code_pace: float = 2.0):
        self.data = normalise(data)
        self.code_pace = code_pace
        self._named = {}                                   # step key -> [group names]
        for name, g in self.data["groups"].items():
            for key in (g.get("members") or {}):
                self._named.setdefault(key, []).append(name)

    @classmethod
    def for_scene_file(cls, scene_file, code_pace: float) -> "Timing":
        return cls(read_timing(Path(scene_file)), code_pace)

    def consts(self) -> dict:
        """Pause lengths, reading model and pace for this video: pacing.DEFAULTS plus "defaults"."""
        c = {**pacing.DEFAULTS, "pace": self.code_pace}
        for k, v in self.data["defaults"].items():
            if k in c:
                c[k] = float(v)
        return c

    def settings(self, scene: str, step: dict) -> dict:
        """What applies to one step (step needs key, fingerprint and site).

        Returns fields (the settings that apply), source ("step", "group", "auto" or "code"),
        named (its named group, if it is a member), auto (its automatic group's id), problems
        (TIMING messages) and used (the entries it matched, for finding orphans).
        """
        key, fp = step["key"], step["fingerprint"]
        aid = auto_id(scene, step)
        out = {"fields": {}, "source": "code", "named": None, "auto": aid, "problems": [], "used": set()}

        own = self.data["steps"].get(key)
        if own is not None:
            if own.get("expect") != fp:
                out["problems"].append(f"timing.json step entry not applied: it expects {own.get('expect')!r}, "
                                       f"the step is now {fp!r}")
            elif (bad := _invalid(own)):
                out["problems"].append(f"timing.json step entry not applied: {bad}")
            else:
                out["used"].add(("steps", key))
                out["fields"] = {f: own[f] for f in FIELDS if f in own}
                out["source"] = "step"

        names = self._named.get(key, [])
        if len(names) > 1:
            out["problems"].append(f"in more than one named group ({', '.join(names)}): using {names[0]!r}")
        if names:
            g = self.data["groups"][names[0]]
            expect = g["members"][key]
            if expect != fp:
                out["problems"].append(f"named group {names[0]!r} not applied: it expects {expect!r}, "
                                       f"the step is now {fp!r}")
            elif (bad := _invalid(g)):
                out["problems"].append(f"named group {names[0]!r} not applied: {bad}")
            else:
                out["used"].add(("groups", names[0], key))
                out["named"] = names[0]
                if out["source"] == "code":
                    out["fields"] = {f: g[f] for f in FIELDS if f in g}
                    out["source"] = "group"

        a = self.data["auto"].get(aid)
        if a is not None and self.data["auto_groups"]:
            if (bad := _invalid(a)):
                out["problems"].append(f"automatic group not applied: {bad}")
            else:
                out["used"].add(("auto", aid))
                if out["source"] == "code" and out["named"] is None:
                    out["fields"] = {f: a[f] for f in FIELDS if f in a}
                    out["source"] = "auto"
        return out

    def orphans(self, scene: str, used: set, steps: dict) -> list[dict]:
        """Entries for this clip that matched no step. steps: key -> fingerprint of the clip's steps."""
        out = []
        for key, e in self.data["steps"].items():
            if key.startswith(scene + "/") and ("steps", key) not in used:
                now = steps.get(key)
                out.append({"section": "steps", "id": key, "expect": e.get("expect"), "now": now,
                            "msg": "timing.json step entry matches no step" if now is None else
                                   f"timing.json step entry expects {e.get('expect')!r}, the step is now {now!r}"})
        for name, g in self.data["groups"].items():
            for key, expect in (g.get("members") or {}).items():
                if key.startswith(scene + "/") and ("groups", name, key) not in used:
                    now = steps.get(key)
                    out.append({"section": "groups", "group": name, "id": key, "expect": expect, "now": now,
                                "msg": f"member of named group {name!r} matches no step" if now is None else
                                       f"member of named group {name!r} expects {expect!r}, the step is now {now!r}"})
        if self.data["auto_groups"]:
            for aid, e in self.data["auto"].items():
                if aid.startswith(scene + "|") and ("auto", aid) not in used:
                    out.append({"section": "auto", "id": aid, "expect": None, "now": None,
                                "msg": f"automatic group {e.get('name') or aid.split('|', 2)[2]!r} matches no step"})
        return out


# ---------------------------------------------------------------- the timeline

def pause_of(step: dict, fields: dict, pace: float) -> tuple[str | None, float | None, str]:
    """(kind, seconds or None for the kind's default, set_by) of a step's pause: the code's, then timing.json's."""
    cp = step.get("code_pause")
    kind, seconds, set_by = None, None, "code"
    if cp is not None:
        kind = cp["kind"]
        seconds = cp["wait"] * pace if kind == "wait" else cp.get("seconds")
    if "pause" in fields:
        kind, seconds, set_by = fields["pause"], None, "timing.json"
    if "seconds" in fields:
        seconds, set_by, kind = float(fields["seconds"]), "timing.json", kind or "custom"
    return kind, seconds, set_by


def default_seconds(kind: str, need: float, c: dict) -> float:
    if kind == "think":
        return max(c["think"], need)
    if kind == "read":
        return need
    return {"none": 0.0, "tick": c["tick"], "register": c["register"]}[kind]


PACING_END = 'the clip ends without a pause: end on pause("think") or pause("read")'


def pacing_motion(step: dict) -> str:
    return (f"{step['fingerprint']} moves something ({step['motion']:.1f} units) and the next step starts with "
            'no pause: add pause("register"), or pause("none") if the chain is deliberate')


def simulate(record: dict, tm: Timing, fps: float | None = None) -> dict:
    """Each step's timing under tm, from the facts a render recorded (utils/layout.py LessonScene).

    Mirrors LessonScene.play / _hold / _close_step, counting frames the way Manim writes them,
    so for the timing.json a clip was rendered with it reproduces the render exactly (LessonScene
    checks this after every render). fps: count frames at another rate, e.g. the final's 60
    (the tuning page does, so a small speed change shows even when the draft's 15 fps rounds it away).
    """
    scene, fps = record["scene"], fps or record["fps"]
    c = tm.consts()
    pace = c["pace"]
    units = {int(k): v["units"] for k, v in record.get("texts", {}).items()}
    frame = 0

    def hold(seconds, frozen):
        return pacing.frames(seconds, fps, frozen) if seconds > 0 else 0

    for e in record.get("pre_extra", []):
        frame += hold(e["wait"] * pace, e["frozen"])
    appeared, last_read, used, out = {}, set(), set(), []
    steps = record["steps"]
    for i, s in enumerate(steps):
        st = tm.settings(scene, s)
        used |= st["used"]
        fl = st["fields"]
        speed = float(fl.get("speed", 1.0))
        start = frame / fps
        frame += pacing.frames(s["base"] * (pace / speed), fps, s["anim_frozen"])
        now = frame / fps
        for t in s["new_texts"]:
            appeared[t] = now
        kind, seconds, set_by = pause_of(s, fl, pace)
        n_units = None
        if kind in ("read", "think"):
            unread = [(appeared.get(t, now), units[t]) for t in s["on_screen"] if t not in last_read]
            need, n_units = pacing.read_seconds(unread, now, c)
            last_read = set(s["on_screen"])
            if seconds is None:
                seconds = default_seconds(kind, need, c)
        elif kind is not None and seconds is None:
            seconds = default_seconds(kind, 0.0, c)
        frozen = (s.get("pause") or {}).get("frozen", s["static_after"])
        held = hold(seconds, frozen) if kind is not None else 0
        frame += held
        extra = 0
        for e in s.get("extra", []):
            extra += hold(e["wait"] * pace, e["frozen"])
        frame += extra
        problems = [("TIMING", p) for p in st["problems"]]
        if kind is None:
            if i == len(steps) - 1:
                problems.append(("PACING", PACING_END))
            elif s["moves"]:
                problems.append(("PACING", pacing_motion(s)))
        out.append({
            "key": s["key"], "start": start, "anim": now - start, "speed": speed,
            "pause": None if kind is None else {"kind": kind, "seconds": seconds, "set_by": set_by,
                                                 "units": n_units, "dur": held / fps},
            "extra": extra / fps, "fields": fl, "source": st["source"], "named": st["named"],
            "auto": st["auto"], "problems": problems,
        })
    keys = {s["key"]: s["fingerprint"] for s in steps}
    return {"scene": scene, "duration": frame / fps, "consts": c, "steps": out,
            "orphans": tm.orphans(scene, used, keys)}


def disagreement(record: dict, sim: dict) -> str | None:
    """Where a simulated timeline differs from what the render recorded, or None."""
    half = 0.5 / record["fps"]
    for s, t in zip(record["steps"], sim["steps"]):
        got = (t["start"], t["anim"], (t["pause"] or {}).get("dur", 0.0))
        want = (s["start"], s["anim"], (s["pause"] or {}).get("dur", 0.0))
        if any(abs(a - b) > half for a, b in zip(got, want)):
            return f"{s['key']}: render (start, anim, pause) {tuple(round(x, 3) for x in want)}, " \
                   f"timeline {tuple(round(x, 3) for x in got)}"
    if abs(sim["duration"] - record["duration"]) > half:
        return f"length: render {record['duration']:.3f} s, timeline {sim['duration']:.3f} s"
    return None


# ---------------------------------------------------------------- is a render out of date?

def scene_order(source: str) -> list[str]:
    """Scene classes (those defining construct) in the order the file defines them."""
    tree = ast.parse(source)
    return [n.name for n in tree.body if isinstance(n, ast.ClassDef)
            and any(isinstance(f, ast.FunctionDef) and f.name == "construct" for f in n.body)]


def clip_hash(scene_file: Path, scene: str) -> str:
    """Fingerprint of the code one clip runs: the file without the other clips' classes.

    Comments, blank lines and docstrings don't count (it hashes the syntax tree), so they don't
    make a render out of date; text and code changes do.
    """
    src = Path(scene_file).read_text(encoding="utf-8")
    tree = ast.parse(src)
    others = set(scene_order(src)) - {scene}
    tree.body = [n for n in tree.body if not (isinstance(n, ast.ClassDef) and n.name in others)]
    return hashlib.sha1(_code_dump(tree).encode()).hexdigest()[:12]


def _code_dump(tree) -> str:
    """The syntax tree without docstrings (bare string statements), which change no picture."""
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list):
            kept = [n for n in body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)
                                            and isinstance(n.value.value, str))]
            node.body = kept or [ast.Pass()]
    return ast.dump(tree)


def utils_hash() -> str:
    """Fingerprint of the helpers every clip uses (utils/*.py except the tuning page's server and
    the file locations, which change no picture)."""
    h = hashlib.sha1()
    for p in sorted((ROOT / "utils").glob("*.py")):
        if p.name not in ("tune.py", "paths.py"):
            h.update(p.name.encode() + _code_dump(ast.parse(p.read_text(encoding="utf-8"))).encode())
    return h.hexdigest()[:12]


def record_path(scene_file: Path, scene: str, quality: str = "480p15") -> Path:
    return WORK / "steps" / Path(scene_file).stem / quality / f"{scene}.json"


def staleness(scene_file: Path, record: dict | None, tm: Timing | None = None) -> list[str]:
    """Why a clip's render no longer matches its code or timing.json (empty if it does)."""
    if record is None:
        return ["never rendered"]
    why = []
    if record.get("code_hash") != clip_hash(scene_file, record["scene"]):
        why.append("its code changed since the render")
    if record.get("utils_hash") != utils_hash():
        why.append("utils/ changed since the render")
    if not why:
        tm = tm or Timing.for_scene_file(scene_file, record["code_pace"])
        if disagreement(record, simulate(record, tm)):
            why.append("timing.json changed since the render")
    return why
