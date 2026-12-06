"""utils/timing.py: timing.json's shape, which setting applies to a step, orphaned entries, the
timeline simulator on a hand-built step record, and the out-of-date checks."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from utils import pacing, timing


def step(key, fp="FadeIn(Tex)", func="Demo.construct", code="self.play(x)"):
    """What Timing.settings needs of a step."""
    return {"key": key, "fingerprint": fp, "site": {"func": func, "code": code}}


AUTO = "Demo|Demo.construct|self.play(x)"


class Shape(unittest.TestCase):
    def test_empty_file_reads_in_full_shape(self):
        self.assertEqual(timing.normalise(None),
                         {"defaults": {}, "auto_groups": True, "steps": {}, "groups": {}, "auto": {}})

    def test_older_files_keep_step_keys_at_the_top(self):
        data = timing.normalise({"Demo/main/1": {"speed": 2}, "steps": {"Demo/main/2": {"speed": 3}}})
        self.assertEqual(data["steps"], {"Demo/main/1": {"speed": 2}, "Demo/main/2": {"speed": 3}})

    def test_auto_groups_can_be_switched_off(self):
        self.assertFalse(timing.normalise({"auto_groups": False})["auto_groups"])

    def test_read_timing_beside_the_scene_file(self):
        with tempfile.TemporaryDirectory() as d:
            sf = Path(d) / "demo" / "demo.py"
            sf.parent.mkdir()
            self.assertEqual(timing.read_timing(sf), timing.normalise({}))
            (sf.parent / "timing.json").write_text(json.dumps({"defaults": {"pace": 1.5}}), encoding="utf-8")
            self.assertEqual(timing.read_timing(sf)["defaults"], {"pace": 1.5})

    def test_record_path(self):
        p = timing.record_path(Path("videos/demo/demo.py"), "Demo", "1080p60")
        self.assertEqual(p, timing.WORK / "steps" / "demo" / "1080p60" / "Demo.json")


class Consts(unittest.TestCase):
    def test_pacing_defaults_and_the_code_pace(self):
        self.assertEqual(timing.Timing(None, code_pace=2.0).consts(), {**pacing.DEFAULTS, "pace": 2.0})

    def test_a_video_changes_its_own_defaults(self):
        c = timing.Timing({"defaults": {"register": "1.5", "pace": 1, "nonsense": 9}}, 2.0).consts()
        self.assertEqual(c["register"], 1.5)                    # numbers as text are read as numbers
        self.assertEqual(c["pace"], 1.0)
        self.assertNotIn("nonsense", c)                         # unknown keys are ignored
        self.assertEqual(c["think"], pacing.THINK)


class WhichSettingApplies(unittest.TestCase):
    """A step's own entry, else its named group, else its automatic group, else the code."""

    def settings(self, data, s=None):
        return timing.Timing(data).settings("Demo", s or step("Demo/main/1"))

    def test_nothing_set_means_the_code(self):
        st = self.settings({})
        self.assertEqual((st["fields"], st["source"], st["named"], st["problems"]), ({}, "code", None, []))
        self.assertEqual(st["auto"], AUTO)

    def test_step_entry(self):
        st = self.settings({"steps": {"Demo/main/1": {"speed": 1.5, "pause": "tick", "expect": "FadeIn(Tex)",
                                                       "why": "quicker"}}})
        self.assertEqual(st["fields"], {"speed": 1.5, "pause": "tick"})   # expect and why are not settings
        self.assertEqual(st["source"], "step")
        self.assertIn(("steps", "Demo/main/1"), st["used"])

    def test_step_entry_for_a_changed_step_is_not_applied(self):
        st = self.settings({"steps": {"Demo/main/1": {"speed": 1.5, "expect": "Create(Line)"}}})
        self.assertEqual((st["fields"], st["source"]), ({}, "code"))
        self.assertEqual(len(st["problems"]), 1)
        self.assertIn("'Create(Line)'", st["problems"][0])
        self.assertIn("'FadeIn(Tex)'", st["problems"][0])
        self.assertEqual(st["used"], set())

    def test_step_entry_without_expect_is_not_applied(self):
        st = self.settings({"steps": {"Demo/main/1": {"speed": 1.5}}})
        self.assertEqual(st["source"], "code")
        self.assertEqual(len(st["problems"]), 1)

    def test_invalid_entries_are_reported_not_applied(self):
        for bad in ({"pause": "longish"}, {"speed": 0}, {"speed": -1}, {"speed": "fast"}, {"seconds": -0.5},
                    {"seconds": None}):
            with self.subTest(entry=bad):
                st = self.settings({"steps": {"Demo/main/1": {**bad, "expect": "FadeIn(Tex)"}}})
                self.assertEqual(st["source"], "code")
                self.assertEqual(len(st["problems"]), 1)

    def test_zero_seconds_is_valid(self):
        st = self.settings({"steps": {"Demo/main/1": {"seconds": 0, "expect": "FadeIn(Tex)"}}})
        self.assertEqual((st["fields"], st["problems"]), ({"seconds": 0}, []))

    def test_named_group(self):
        data = {"groups": {"flicks": {"members": {"Demo/main/1": "FadeIn(Tex)"}, "speed": 1.2, "why": "x"}}}
        st = self.settings(data)
        self.assertEqual((st["fields"], st["source"], st["named"]), ({"speed": 1.2}, "group", "flicks"))
        self.assertIn(("groups", "flicks", "Demo/main/1"), st["used"])

    def test_named_group_for_a_changed_step_is_not_applied(self):
        st = self.settings({"groups": {"flicks": {"members": {"Demo/main/1": "Create(Line)"}, "speed": 1.2}}})
        self.assertEqual((st["fields"], st["source"], st["named"]), ({}, "code", None))
        self.assertEqual(len(st["problems"]), 1)

    def test_invalid_named_group(self):
        st = self.settings({"groups": {"flicks": {"members": {"Demo/main/1": "FadeIn(Tex)"}, "pause": "nap"}}})
        self.assertEqual(st["source"], "code")
        self.assertIn("unknown pause kind", st["problems"][0])

    def test_step_entry_detaches_the_step_from_its_group(self):
        # The fields the step entry lacks come from the code, not from the group.
        data = {"steps": {"Demo/main/1": {"speed": 2, "expect": "FadeIn(Tex)"}},
                "groups": {"flicks": {"members": {"Demo/main/1": "FadeIn(Tex)"}, "pause": "tick", "speed": 1.2}}}
        st = self.settings(data)
        self.assertEqual((st["fields"], st["source"]), ({"speed": 2}, "step"))
        self.assertEqual(st["named"], "flicks")                  # still a member, so not an orphan
        self.assertIn(("groups", "flicks", "Demo/main/1"), st["used"])

    def test_in_two_named_groups_the_first_wins(self):
        data = {"groups": {"a": {"members": {"Demo/main/1": "FadeIn(Tex)"}, "speed": 2},
                           "b": {"members": {"Demo/main/1": "FadeIn(Tex)"}, "speed": 3}}}
        st = self.settings(data)
        self.assertEqual((st["fields"], st["named"]), ({"speed": 2}, "a"))
        self.assertIn("more than one named group (a, b)", st["problems"][0])

    def test_automatic_group(self):
        st = self.settings({"auto": {AUTO: {"name": "flick", "speed": 0.8}}})
        self.assertEqual((st["fields"], st["source"]), ({"speed": 0.8}, "auto"))
        self.assertIn(("auto", AUTO), st["used"])

    def test_automatic_groups_switched_off(self):
        st = self.settings({"auto_groups": False, "auto": {AUTO: {"speed": 0.8}}})
        self.assertEqual((st["fields"], st["source"], st["used"]), ({}, "code", set()))

    def test_named_group_beats_automatic_group(self):
        data = {"groups": {"flicks": {"members": {"Demo/main/1": "FadeIn(Tex)"}, "pause": "tick"}},
                "auto": {AUTO: {"speed": 0.8}}}
        st = self.settings(data)
        self.assertEqual((st["fields"], st["source"]), ({"pause": "tick"}, "group"))
        self.assertIn(("auto", AUTO), st["used"])               # matched, so not an orphan

    def test_step_entry_beats_automatic_group(self):
        data = {"steps": {"Demo/main/1": {"pause": "none", "expect": "FadeIn(Tex)"}}, "auto": {AUTO: {"speed": 0.8}}}
        self.assertEqual(self.settings(data)["fields"], {"pause": "none"})

    def test_invalid_automatic_group(self):
        st = self.settings({"auto": {AUTO: {"speed": "quick"}}})
        self.assertEqual(st["source"], "code")
        self.assertIn("automatic group not applied", st["problems"][0])

    def test_auto_id_without_a_call_site(self):
        self.assertEqual(timing.auto_id("Demo", {"key": "Demo/main/1"}), "Demo|?|?")


class Orphans(unittest.TestCase):
    """Entries for a clip that matched none of its steps."""

    def orphans(self, data, used=frozenset(), steps=None):
        return timing.Timing(data).orphans("Demo", set(used), steps or {"Demo/main/1": "FadeIn(Tex)"})

    def test_step_entry_for_a_missing_step(self):
        [o] = self.orphans({"steps": {"Demo/main/9": {"speed": 2, "expect": "FadeIn(Tex)"}}})
        self.assertEqual((o["section"], o["id"], o["now"]), ("steps", "Demo/main/9", None))
        self.assertIn("matches no step", o["msg"])

    def test_step_entry_for_a_changed_step(self):
        [o] = self.orphans({"steps": {"Demo/main/1": {"speed": 2, "expect": "Create(Line)"}}})
        self.assertEqual((o["expect"], o["now"]), ("Create(Line)", "FadeIn(Tex)"))

    def test_used_entries_and_other_clips_are_not_orphans(self):
        data = {"steps": {"Demo/main/1": {"expect": "FadeIn(Tex)"}, "Other/main/1": {"expect": "x"},
                          "DemoTwo/main/1": {"expect": "x"}}}                 # "Demo" doesn't claim "DemoTwo"
        self.assertEqual(self.orphans(data, used={("steps", "Demo/main/1")}), [])

    def test_named_group_member(self):
        [o] = self.orphans({"groups": {"flicks": {"members": {"Demo/main/9": "FadeIn(Tex)"}}}})
        self.assertEqual((o["section"], o["group"], o["id"]), ("groups", "flicks", "Demo/main/9"))

    def test_automatic_group_uses_its_name_or_code(self):
        data = {"auto": {"Demo|f|self.play(a)": {"name": "flick"}, "Demo|f|self.play(b)": {}}}
        msgs = sorted(o["msg"] for o in self.orphans(data))
        self.assertEqual(msgs, ["automatic group 'flick' matches no step",
                                "automatic group 'self.play(b)' matches no step"])

    def test_automatic_groups_switched_off_are_not_reported(self):
        self.assertEqual(self.orphans({"auto_groups": False, "auto": {"Demo|f|self.play(a)": {}}}), [])


class PauseOf(unittest.TestCase):
    """A step's pause: the code's, as timing.json changes it."""

    def test_no_pause(self):
        self.assertEqual(timing.pause_of({"code_pause": None}, {}, 2.0), (None, None, "code"))

    def test_code_pause(self):
        self.assertEqual(timing.pause_of({"code_pause": {"kind": "read", "seconds": None}}, {}, 2.0),
                         ("read", None, "code"))
        self.assertEqual(timing.pause_of({"code_pause": {"kind": "register", "seconds": 3}}, {}, 2.0),
                         ("register", 3, "code"))

    def test_old_wait_is_stretched_by_the_pace(self):
        self.assertEqual(timing.pause_of({"code_pause": {"kind": "wait", "wait": 1.5}}, {}, 2.0), ("wait", 3.0, "code"))

    def test_timing_json_kind_replaces_the_code_seconds(self):
        cp = {"code_pause": {"kind": "register", "seconds": 3}}
        self.assertEqual(timing.pause_of(cp, {"pause": "think"}, 2.0), ("think", None, "timing.json"))

    def test_timing_json_seconds_keep_the_kind(self):
        cp = {"code_pause": {"kind": "read", "seconds": None}}
        self.assertEqual(timing.pause_of(cp, {"seconds": "2.5"}, 2.0), ("read", 2.5, "timing.json"))

    def test_timing_json_seconds_where_the_code_has_no_pause(self):
        self.assertEqual(timing.pause_of({"code_pause": None}, {"seconds": 1}, 2.0), ("custom", 1.0, "timing.json"))

    def test_timing_json_kind_and_seconds(self):
        self.assertEqual(timing.pause_of({"code_pause": None}, {"pause": "tick", "seconds": 0.5}, 2.0),
                         ("tick", 0.5, "timing.json"))


# ---------------------------------------------------------------- the timeline

FPS = 16                                   # 1/16 s and the constants below are exact in binary,
EXACT = {"tick": 0.25, "register": 1.0,    # so the hand-worked times below are exact too
         "think": 4.0, "read_base": 0.5, "read_per_unit": 0.25, "read_min": 2.0}


def rec_step(key, base, fp, new=(), on=(), pause=None, moves=False, extra=(), code="self.play(x)"):
    """One step as LessonScene records it (the fields simulate reads)."""
    code_pause = None
    if pause:
        code_pause = {"kind": "wait", "wait": pause[1]} if pause[0] == "wait" else {"kind": pause[0], "seconds": pause[1]}
    return {"key": key, "stage": key.split("/")[1], "n": int(key.rsplit("/", 1)[1]), "fingerprint": fp,
            "site": {"func": "Demo.construct", "code": code}, "base": base, "anim_frozen": False,
            "new_texts": list(new), "on_screen": list(on), "static_after": True, "code_pause": code_pause,
            "pause": None, "moves": moves, "motion": 1.0 if moves else 0.0,
            "extra": [{"wait": w, "frozen": True} for w in extra]}


def record():
    """A clip of three steps, timed by hand below (pace 2, 16 fps, the EXACT constants):

      before    wait(0.5): 1.0 s                                                  -> 1.0
      1  anim   base 1.0 -> 2.0 s                                                 -> 3.0
         read   text 1 (8 units) appeared at 3.0: 0.5 + 8 x 0.25 = 2.5 s          -> 5.5
      2  anim   base 0.5 -> 1.0 s, moves, no pause (a PACING problem)            -> 6.5
         wait   wait(0.25) after the step: 0.5 s                                  -> 7.0
      3  anim   base 0.75 -> 1.5 s                                                -> 8.5
         read   text 1 was read at step 1. Text 2 (12 units) appeared at 6.5: read by 10.0;
                text 3 (4 units) appeared at 8.5: read by 11.5. 11.5 - 8.5 = 3.0 s   -> 11.5
    """
    return {"scene": "Demo", "fps": FPS, "code_pace": 2.0,
            "texts": {"1": {"units": 8}, "2": {"units": 12}, "3": {"units": 4}},
            "pre_extra": [{"wait": 0.5, "frozen": True}],
            "steps": [rec_step("Demo/set-up/1", 1.0, "FadeIn(Tex)", new=[1], on=[1], pause=("read", None)),
                      rec_step("Demo/set-up/2", 0.5, "Create(Line)", new=[2], on=[1, 2], moves=True, extra=[0.25]),
                      rec_step("Demo/main/1", 0.75, "Write(MathTex)", new=[3], on=[1, 2, 3], pause=("read", None))]}


def tm(**data):
    return timing.Timing({"defaults": EXACT, **data}, code_pace=2.0)


def times(sim):
    return [(s["start"], s["anim"], (s["pause"] or {}).get("dur")) for s in sim["steps"]]


class Simulate(unittest.TestCase):
    def test_hand_worked_timeline(self):
        sim = timing.simulate(record(), tm())
        self.assertEqual(times(sim), [(1.0, 2.0, 2.5), (5.5, 1.0, None), (7.0, 1.5, 3.0)])
        self.assertEqual(sim["duration"], 11.5)
        s1, s2, s3 = sim["steps"]
        self.assertEqual(s1["pause"], {"kind": "read", "seconds": 2.5, "set_by": "code", "units": 8, "dur": 2.5})
        self.assertEqual(s2["extra"], 0.5)
        self.assertEqual(s3["pause"]["units"], 16)               # text 1 was read at step 1
        self.assertEqual(sim["orphans"], [])
        self.assertEqual(sim["consts"], {**EXACT, "pace": 2.0})

    def test_a_moving_step_without_a_pause_is_a_pacing_problem(self):
        s1, s2, s3 = timing.simulate(record(), tm())["steps"]
        self.assertEqual((s1["problems"], s3["problems"]), ([], []))
        [(kind, msg)] = s2["problems"]
        self.assertEqual(kind, "PACING")
        self.assertIn("Create(Line) moves something (1.0 units)", msg)

    def test_a_clip_that_ends_without_a_pause(self):
        r = record()
        r["steps"][2]["code_pause"] = None
        sim = timing.simulate(r, tm())
        self.assertEqual(sim["steps"][2]["problems"], [("PACING", timing.PACING_END)])
        self.assertEqual(sim["duration"], 8.5)

    def test_step_speed_moves_every_later_step(self):
        sim = timing.simulate(record(), tm(steps={"Demo/set-up/1": {"speed": 2, "expect": "FadeIn(Tex)"}}))
        self.assertEqual(times(sim), [(1.0, 1.0, 2.5), (4.5, 1.0, None), (6.0, 1.5, 3.0)])
        self.assertEqual((sim["steps"][0]["speed"], sim["steps"][0]["source"]), (2.0, "step"))
        self.assertEqual(sim["duration"], 10.5)

    def test_group_adds_a_pause_where_the_code_has_none(self):
        data = {"groups": {"g": {"members": {"Demo/set-up/2": "Create(Line)"}, "pause": "register"}}}
        sim = timing.simulate(record(), tm(**data))
        s2 = sim["steps"][1]
        self.assertEqual(s2["pause"], {"kind": "register", "seconds": 1.0, "set_by": "timing.json", "units": None,
                                       "dur": 1.0})
        self.assertEqual(s2["problems"], [])                     # the pause answers the PACING problem
        self.assertEqual((s2["source"], s2["named"]), ("group", "g"))
        # Step 3 starts 1 s later, so text 2 has been read for longer: its read pause needs
        # 2.0 s (11.5 - 9.5), not 3.0, and the clip ends at 11.5 as before.
        self.assertEqual(times(sim)[2], (8.0, 1.5, 2.0))
        self.assertEqual(sim["duration"], 11.5)

    def test_pause_none_holds_nothing(self):
        sim = timing.simulate(record(), tm(steps={"Demo/set-up/1": {"pause": "none", "expect": "FadeIn(Tex)"}}))
        self.assertEqual(sim["steps"][0]["pause"]["dur"], 0.0)
        # Text 1 went unread at step 1, so step 3's read pause covers it too: texts 1, 2, 3
        # appeared at 3.0, 4.0, 6.0 and are read by 5.5, 9.0, 10.5.
        self.assertEqual(sim["steps"][2]["pause"]["units"], 24)
        self.assertEqual(sim["duration"], 10.5)

    def test_seconds_override_a_read_pause(self):
        sim = timing.simulate(record(), tm(steps={"Demo/main/1": {"seconds": 1.25, "expect": "Write(MathTex)"}}))
        p = sim["steps"][2]["pause"]
        self.assertEqual((p["kind"], p["seconds"], p["set_by"], p["units"]), ("read", 1.25, "timing.json", 16))
        self.assertEqual(sim["duration"], 9.75)

    def test_video_pace_stretches_animations_and_old_waits_not_pauses(self):
        sim = timing.simulate(record(), timing.Timing({"defaults": {**EXACT, "pace": 1.0}}, code_pace=2.0))
        # before 0.5; 1: anim 1.0, read 2.5; 2: anim 0.5, wait 0.25; 3: anim 0.75 and its read pause
        self.assertEqual(times(sim)[:2], [(0.5, 1.0, 2.5), (4.0, 0.5, None)])
        self.assertEqual(sim["steps"][2]["start"], 4.75)

    def test_automatic_group(self):
        sim = timing.simulate(record(), tm(auto={AUTO: {"speed": 0.5}}))
        self.assertEqual([s["source"] for s in sim["steps"]], ["auto"] * 3)
        self.assertEqual(times(sim)[0][1], 4.0)

    def test_a_stale_entry_is_reported_and_listed_as_an_orphan(self):
        sim = timing.simulate(record(), tm(steps={"Demo/main/1": {"speed": 2, "expect": "FadeIn(Tex)"},
                                                   "Demo/main/7": {"speed": 2, "expect": "FadeIn(Tex)"}}))
        self.assertEqual(sim["duration"], 11.5)                  # neither applied
        self.assertEqual(sim["steps"][2]["problems"][0][0], "TIMING")
        self.assertEqual(sorted(o["id"] for o in sim["orphans"]), ["Demo/main/1", "Demo/main/7"])

    def test_counting_at_another_frame_rate(self):
        sim = timing.simulate(record(), tm(), fps=60)
        self.assertAlmostEqual(sim["duration"], 11.5, delta=1 / 60)

    def test_pacing_defaults_when_the_video_sets_none(self):
        r = record()
        r["pre_extra"] = []
        r["steps"] = r["steps"][:1]
        sim = timing.simulate(r, timing.Timing(None, code_pace=2.0))
        # anim 2.0 s; text 1 (8 units): 0.4 + 8 x 0.2 = 2.0 s, which is also READ_MIN
        self.assertAlmostEqual(sim["steps"][0]["pause"]["seconds"], 2.0)
        self.assertAlmostEqual(sim["duration"], 4.0, delta=1 / FPS)


def rendered(r, tm_):
    """r with the times a render under tm_ would have recorded."""
    sim = timing.simulate(r, tm_)
    for s, t in zip(r["steps"], sim["steps"]):
        s["start"], s["anim"] = t["start"], t["anim"]
        if t["pause"]:
            s["pause"] = {"dur": t["pause"]["dur"], "frozen": True}
    r["duration"] = sim["duration"]
    return r


class Disagreement(unittest.TestCase):
    def test_the_same_timeline_agrees(self):
        r = rendered(record(), tm())
        self.assertIsNone(timing.disagreement(r, timing.simulate(r, tm())))

    def test_less_than_half_a_frame_is_agreement(self):
        r = rendered(record(), tm())
        r["steps"][2]["start"] += 0.4 / FPS
        self.assertIsNone(timing.disagreement(r, timing.simulate(r, tm())))

    def test_a_step_that_differs_is_named(self):
        r = rendered(record(), tm())
        r["steps"][2]["start"] += 0.1
        self.assertTrue(timing.disagreement(r, timing.simulate(r, tm())).startswith("Demo/main/1: "))

    def test_a_length_that_differs(self):
        r = rendered(record(), tm())
        r["duration"] += 1.0
        self.assertTrue(timing.disagreement(r, timing.simulate(r, tm())).startswith("length: "))


# ---------------------------------------------------------------- out of date

SCENES = '''"""Two clips."""
from manim import *


def helper():
    return 1


class First(Scene):
    """The first clip."""

    def construct(self):
        self.add(Tex("one"))


class NotAScene:
    pass


class Second(Scene):
    def construct(self):
        self.add(Tex("two"))
'''


class OutOfDate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file = Path(self.tmp.name) / "demo" / "demo.py"
        self.file.parent.mkdir()
        self.file.write_text(SCENES, encoding="utf-8")

    def edit(self, old, new):
        self.file.write_text(self.file.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")

    def test_scene_order(self):
        self.assertEqual(timing.scene_order(SCENES), ["First", "Second"])

    def test_a_clip_hash_ignores_comments_docstrings_and_the_other_clips(self):
        before = timing.clip_hash(self.file, "First")
        self.edit('"""The first clip."""', '"""Another docstring."""\n    # and a comment')
        self.edit('Tex("two")', 'Tex("deux")')
        self.assertEqual(timing.clip_hash(self.file, "First"), before)

    def test_a_clip_hash_follows_its_text_and_shared_code(self):
        before = timing.clip_hash(self.file, "First")
        self.edit('Tex("one")', 'Tex("un")')
        self.assertNotEqual(timing.clip_hash(self.file, "First"), before)
        before = timing.clip_hash(self.file, "Second")
        self.edit("return 1", "return 2")
        self.assertNotEqual(timing.clip_hash(self.file, "Second"), before)

    def test_utils_hash_ignores_tests_tune_and_paths(self):
        # The reason these tests live in utils/tests/: only .py files directly in utils/ count.
        root = Path(self.tmp.name) / "engine"
        (root / "utils" / "tests").mkdir(parents=True)
        files = {"layout.py": "X = 1\n", "tune.py": "Y = 1\n", "paths.py": "Z = 1\n", "tests/test_a.py": "T = 1\n"}
        for name, src in files.items():
            (root / "utils" / name).write_text(src, encoding="utf-8")
        with mock.patch.object(timing, "ROOT", root):
            h = timing.utils_hash()
            for name in ("tune.py", "paths.py", "tests/test_a.py"):
                (root / "utils" / name).write_text("CHANGED = 2\n", encoding="utf-8")
            (root / "utils" / "layout.py").write_text('"""A docstring."""\n# a comment\nX = 1\n', encoding="utf-8")
            self.assertEqual(timing.utils_hash(), h)
            (root / "utils" / "layout.py").write_text("X = 2\n", encoding="utf-8")
            self.assertNotEqual(timing.utils_hash(), h)

    def test_staleness(self):
        tm_ = tm()
        (self.file.parent / "timing.json").write_text(json.dumps({"defaults": EXACT}), encoding="utf-8")
        r = rendered(record(), tm_)
        r.update(scene="First", code_pace=2.0, code_hash=timing.clip_hash(self.file, "First"),
                 utils_hash=timing.utils_hash())
        for s in r["steps"]:
            s["key"] = s["key"].replace("Demo/", "First/")
        self.assertEqual(timing.staleness(self.file, None), ["never rendered"])
        self.assertEqual(timing.staleness(self.file, r), [])

        (self.file.parent / "timing.json").write_text(json.dumps(
            {"defaults": EXACT, "steps": {"First/set-up/1": {"speed": 2, "expect": "FadeIn(Tex)"}}}), encoding="utf-8")
        self.assertEqual(timing.staleness(self.file, r), ["timing.json changed since the render"])

        self.assertEqual(timing.staleness(self.file, {**r, "utils_hash": "0"}), ["utils/ changed since the render"])
        self.edit('Tex("one")', 'Tex("un")')
        self.assertEqual(timing.staleness(self.file, r), ["its code changed since the render"])


if __name__ == "__main__":
    unittest.main()
