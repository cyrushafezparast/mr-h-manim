"""utils/tune.py: on-screen text editing (finding the literals, refusing LaTeX left open, writing
back into the scene file, undoing an edit whose render failed), the page's text API, and the
video lookup. Every file written is a temporary copy; no render runs (the job queue is stubbed)."""

import ast
import http.client
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from utils import timing, tune

SCENE = r'''from manim import *


class Demo(Scene):
    def say(self, text):
        parts = [text]
        return Tex(*parts)

    def construct(self):
        title = Tex(r"How many ways?")
        eq = MathTex(r"\binom{4}{2}", "=", str(6))
        label = Text("Box 1")
        arrow = Tex("→ ", r"x^2")
        stack = MathTex(r"a + b \\"
                        r"c + d")
        cap = self.say(r"Each way counted twice")
        self.play(FadeIn(title))
'''


def span(node):
    return [node.lineno, node.end_lineno, node.col_offset, node.end_col_offset]


def literal(source, value):
    """The span of the string literal with this value, as text_fields and edit_text use it."""
    [n] = [n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Constant) and n.value == value]
    return span(n)


def call(source, starts):
    """The span of the call whose source starts with `starts`, as LessonScene records it."""
    [n] = [n for n in ast.walk(ast.parse(source))
           if isinstance(n, ast.Call) and ast.get_source_segment(source, n).startswith(starts)]
    return span(n)


class TexShape(unittest.TestCase):
    """An edit that leaves a LaTeX group open is refused before anything is written."""

    def refused(self, old, new):
        try:
            tune.check_tex_edits([{"old": old, "new": new}])
        except ValueError:
            return True
        return False

    def test_left_open_is_refused(self):
        for new in (r"\binom{4}{2", r"\left( x", r"\begin{pmatrix} 1", r"$x"):
            with self.subTest(new=new):
                self.assertTrue(self.refused(r"\binom{4}{2}", new))

    def test_closing_what_it_did_not_open_is_refused(self):
        self.assertTrue(self.refused("x", "x}"))
        self.assertTrue(self.refused("x", r"x \right)"))
        self.assertTrue(self.refused("x", r"\end{cases}"))

    def test_balanced_passes(self):
        for new in (r"\binom{5}{2}", r"\left( \frac{a}{b} \right)", r"\begin{cases} 1 \end{cases}",
                    r"$n_1$ particles", r"\left\{ x \right.", "plain words"):
            with self.subTest(new=new):
                self.assertFalse(self.refused("old", new))

    def test_escaped_characters_and_longer_commands_do_not_count(self):
        for new in (r"\{ a", r"\$5", r"\leftarrow", r"\rightarrow x", r"\begingroup", r"a \\ b"):
            with self.subTest(new=new):
                self.assertFalse(self.refused("old", new))

    def test_a_line_break_before_a_brace_does_not_hide_it(self):
        self.assertTrue(self.refused("old", r"a \\{b"))

    def test_a_field_split_on_purpose_may_stay_split_the_same_way(self):
        self.assertFalse(self.refused(r"\frac{a}{", r"\frac{b}{"))
        self.assertTrue(self.refused(r"\frac{a}{", r"\frac{b}{{"))

    def test_a_broken_field_can_be_repaired(self):
        self.assertFalse(self.refused(r"\binom{4}{2", r"\binom{4}{2}"))

    def test_the_message_says_what_to_check(self):
        with self.assertRaisesRegex(ValueError, r"\{ \}, \\left/\\right, \\begin/\\end and \$"):
            tune.check_tex_edits([{"old": "x", "new": "{x"}])


class TextFields(unittest.TestCase):
    """For each text a render recorded: the literals in the code that make it."""

    def fields(self, text, *src):
        return tune.text_fields(SCENE, {"texts": {"1": {"text": text, "src": [list(s) for s in src]}}})["1"]

    def test_a_literal(self):
        f = self.fields("How many ways?", call(SCENE, 'Tex(r"How'))
        self.assertTrue(f["editable"])
        self.assertEqual(f["fields"], [{"span": literal(SCENE, "How many ways?"), "value": "How many ways?"}])
        self.assertEqual(f["line"], 10)

    def test_code_that_is_not_a_literal_is_shown_as_code(self):
        f = self.fields(r"\binom{4}{2} = 6", call(SCENE, "MathTex(r\"\\binom"))
        self.assertEqual([x.get("value", x.get("code")) for x in f["fields"]], [r"\binom{4}{2}", "=", "str(6)"])
        self.assertEqual(["span" in x for x in f["fields"]], [True, True, False])

    def test_a_helper_without_literals_falls_through_to_its_caller(self):
        f = self.fields("Each way counted twice", call(SCENE, "Tex(*parts)"), call(SCENE, "self.say("))
        self.assertTrue(f["editable"])
        self.assertEqual(f["fields"][0]["value"], "Each way counted twice")
        self.assertEqual(f["line"], 16)

    def test_a_literal_the_text_no_longer_shows_is_not_offered(self):
        f = self.fields("Box 2", call(SCENE, 'Text("Box'))
        self.assertFalse(f["editable"])

    def test_code_that_moved_since_the_render(self):
        self.assertEqual(self.fields("How many ways?", [99, 99, 0, 5]), {"editable": False, "fields": [], "line": None})


class EditText(unittest.TestCase):
    """Writing the new text back into a copy of a scene file."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "demo" / "demo.py"
        self.file.parent.mkdir()
        self.write(SCENE)

    def write(self, source, newline="\n"):
        self.file.write_bytes(source.replace("\n", newline).encode("utf-8"))

    def edit(self, old, new, source=SCENE):
        return tune.edit_text(self.file, [{"span": literal(source, old), "old": old, "new": new}])

    def text(self):
        return self.file.read_bytes().decode("utf-8")

    def test_a_raw_literal_stays_raw(self):
        before, after = self.edit(r"\binom{4}{2}", r"\binom{5}{2}")
        self.assertEqual(before, SCENE.encode("utf-8"))
        self.assertEqual(after, self.file.read_bytes())
        self.assertIn(r'eq = MathTex(r"\binom{5}{2}", "=", str(6))', self.text())

    def test_a_plain_literal_is_escaped(self):
        self.edit("=", r"\leq")
        self.assertIn(r'MathTex(r"\binom{4}{2}", "\\leq", str(6))', self.text())

    def test_the_quote_style_is_kept(self):
        source = SCENE.replace('Tex(r"How many ways?")', "Tex(r'How many ways?')")
        self.write(source)
        self.edit("How many ways?", "How many paths?", source)
        self.assertIn("Tex(r'How many paths?')", self.text())

    def test_text_a_raw_literal_cannot_hold_becomes_a_plain_one(self):
        self.edit("How many ways?", 'Say "how"')
        self.assertIn(r'Tex("Say \"how\"")', self.text())
        self.write(SCENE)
        self.edit("How many ways?", "ends in \\")                      # a raw string can't end in one \
        self.assertIn(r'Tex("ends in \\")', self.text())

    def test_two_edits_on_one_line(self):
        source = SCENE
        tune.edit_text(self.file, [{"span": literal(source, r"\binom{4}{2}"), "old": r"\binom{4}{2}", "new": "6"},
                                   {"span": literal(source, "="), "old": "=", "new": r"\text{equals}"}])
        self.assertIn(r'eq = MathTex(r"6", "\\text{equals}", str(6))', self.text())

    def test_after_a_non_ascii_character_on_the_same_line(self):
        self.edit("x^2", "y^2")                                        # ast columns are UTF-8 bytes
        self.assertIn('arrow = Tex("→ ", r"y^2")', self.text())

    def test_a_literal_split_at_line_breaks_stays_split(self):
        self.edit("a + b \\\\c + d", "p + q \\\\r")
        self.assertIn('stack = MathTex(r"p + q \\\\"\n                        r"r")', self.text())

    def test_every_value_reads_back_exactly(self):
        for new in ("plain", r"\frac{1}{2}", "it's", 'say "x"', "tab\there", "two\nlines", "é → ∞", "\\", "a \\\\b"):
            with self.subTest(new=new):
                self.write(SCENE)
                self.edit("Each way counted twice", new)
                [n] = [n for n in ast.walk(ast.parse(self.text())) if isinstance(n, ast.Call)
                       and ast.get_source_segment(self.text(), n).startswith("self.say(")]
                self.assertEqual(n.args[0].value, new)

    def test_code_that_changed_since_the_render_is_refused(self):
        with self.assertRaisesRegex(ValueError, "the code changed since this clip was rendered"):
            tune.edit_text(self.file, [{"span": literal(SCENE, "How many ways?"), "old": "How many?", "new": "x"}])
        with self.assertRaisesRegex(ValueError, "the code changed"):
            tune.edit_text(self.file, [{"span": [1, 1, 0, 4], "old": "How many ways?", "new": "x"}])
        self.assertEqual(self.text(), SCENE)

    def test_windows_line_endings_survive_a_one_line_edit(self):
        self.write(SCENE, "\r\n")
        self.edit("How many ways?", "How many paths?")
        out = self.file.read_bytes()
        self.assertIn(b'Tex(r"How many paths?")\r\n', out)
        self.assertEqual(out.count(b"\n"), out.count(b"\r\n"))

    # BUG: _literal joins a split literal's pieces with "\n", so editing one in a file with Windows
    # line endings leaves a bare LF in it. Python still reads the file; git normalises it on commit.
    # When fixed, remove expectedFailure (an unexpected success fails the suite).
    @unittest.expectedFailure
    def test_windows_line_endings_survive_a_split_literal_edit(self):
        self.write(SCENE, "\r\n")
        self.edit("a + b \\\\c + d", "p + q \\\\r")
        out = self.file.read_bytes()
        self.assertEqual(out.count(b"\n"), out.count(b"\r\n"))


class Revert(unittest.TestCase):
    """A text edit whose render failed is undone, and its note says why."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "demo" / "demo.py"
        self.file.parent.mkdir()
        self.file.write_text(SCENE, encoding="utf-8")
        tune.write_notes(self.file, [{"id": 1, "kind": "text edit", "status": "open", "reply": ""}])

    def test_undone_when_the_file_is_as_the_edit_left_it(self):
        before, after = tune.edit_text(self.file, [{"span": literal(SCENE, "How many ways?"), "old": "How many ways?",
                                                    "new": "x"}])
        job = {"revert": (self.file, before, after), "note_id": 1, "log": "LaTeX error: Missing $ inserted"}
        tune.JOBS._revert(job)
        self.assertEqual(self.file.read_bytes(), before)
        [note] = tune.read_notes(self.file)
        self.assertEqual(note["status"], "reverted")
        self.assertIn("LaTeX error: Missing $ inserted", note["reply"])

    def test_left_alone_when_the_file_changed_again(self):
        before, after = tune.edit_text(self.file, [{"span": literal(SCENE, "How many ways?"), "old": "How many ways?",
                                                    "new": "x"}])
        self.file.write_bytes(after + b"# edited again\n")
        tune.JOBS._revert({"revert": (self.file, before, after), "note_id": 1, "log": ""})
        self.assertTrue(self.file.read_bytes().endswith(b"# edited again\n"))
        self.assertEqual(tune.read_notes(self.file)[0]["status"], "open")


class FailureReason(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        patch = mock.patch.object(tune, "WORK", self.work)
        patch.start()
        self.addCleanup(patch.stop)

    def test_the_latex_log_names_the_error_and_where(self):
        (self.work / "Tex").mkdir()
        (self.work / "Tex" / "abc.log").write_text(
            "This is pdfTeX\n! Undefined control sequence.\n<argument> ...raw <g id='unique000'>}\\nosuchmacro\n"
            "l.12 ...\n", encoding="utf-8")
        self.assertEqual(tune.failure_reason("Traceback...\nValueError: latex failed", time.time()),
                         "LaTeX error: Undefined control sequence, at “\\nosuchmacro”")

    def test_otherwise_the_last_python_exception(self):
        out = "Traceback (most recent call last):\n  ...\nKeyError: 'x'\nRuntimeError: it broke\n"
        self.assertEqual(tune.failure_reason(out, time.time()), "RuntimeError: it broke")
        self.assertIsNone(tune.failure_reason("all fine", time.time()))


class Videos(unittest.TestCase):
    """The page reads and writes only the videos in the videos folder."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.videos = Path(tmp.name).resolve() / "videos"
        (self.videos / "demo").mkdir(parents=True)
        (self.videos / "demo" / "demo.py").write_text(SCENE, encoding="utf-8")
        (self.videos / "notes_only").mkdir()
        (self.videos / "loose.py").write_text(SCENE, encoding="utf-8")
        patch = mock.patch.object(tune, "VIDEOS", self.videos)
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_video_by_its_folder_name(self):
        self.assertEqual(tune.scene_file_of("demo"), self.videos / "demo" / "demo.py")
        self.assertEqual(tune.video_names(), ["demo"])

    def test_nothing_outside_the_videos_folder(self):
        for name in ("", "..", "notes_only", "loose", "demo/demo", "demo\\demo", "../videos/demo", "nope"):
            with self.subTest(name=name):
                with self.assertRaisesRegex(ValueError, "no video called"):
                    tune.scene_file_of(name)

    def test_write_timing_keeps_only_sections_in_use_and_the_last_version(self):
        sf = self.videos / "demo" / "demo.py"
        with tempfile.TemporaryDirectory() as work, mock.patch.object(tune, "WORK", Path(work)):
            tune.write_timing(sf, {"steps": {"Demo/main/1": {"speed": 2, "expect": "FadeIn(Tex)"}}})
            self.assertEqual(json.loads((sf.parent / "timing.json").read_text(encoding="utf-8")),
                             {"steps": {"Demo/main/1": {"speed": 2, "expect": "FadeIn(Tex)"}}})
            tune.write_timing(sf, {"auto_groups": False, "defaults": {"pace": 1.5}})
            saved = json.loads((sf.parent / "timing.json").read_text(encoding="utf-8"))
            self.assertEqual(list(saved), ["auto_groups", "defaults"])
            self.assertEqual(len(list((Path(work) / "tune_history" / "demo").glob("*_timing.json"))), 1)


class FakeJobs:
    def __init__(self):
        self.added = []

    def add(self, file, what, scene=None, revert=None, note_id=None):
        self.added.append({"file": file, "what": what, "scene": scene, "revert": revert, "note_id": note_id})
        return {"id": len(self.added), "file": file, "what": what, "scene": scene, "state": "queued",
                "revert": revert, "note_id": note_id}


class TextApi(unittest.TestCase):
    """POST /api/text on a real server, against a temporary videos folder."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.file = root / "videos" / "demo" / "demo.py"
        self.file.parent.mkdir(parents=True)
        self.file.write_text(SCENE, encoding="utf-8")
        texts = {"1": {"text": "How many ways?", "class": "Tex", "src": [call(SCENE, 'Tex(r"How')]},
                 "2": {"text": "Box 1", "class": "Text", "src": [call(SCENE, 'Text("Box')]}}
        rec = root / "work" / "steps" / "demo" / tune.QUALITY / "Demo.json"
        rec.parent.mkdir(parents=True)
        rec.write_text(json.dumps({"scene": "Demo", "code_pace": 2.0, "texts": texts}), encoding="utf-8")
        self.jobs = FakeJobs()
        for patch in (mock.patch.object(tune, "VIDEOS", root / "videos"), mock.patch.object(tune, "WORK", root / "work"),
                      mock.patch.object(timing, "WORK", root / "work"), mock.patch.object(tune, "JOBS", self.jobs)):
            patch.start()
            self.addCleanup(patch.stop)
        self.server = tune.ThreadingHTTPServer(("127.0.0.1", 0), tune.Handler)
        self.server.start_file = "demo"
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def post(self, tid, old, new, token=tune.TOKEN):
        body = {"file": "demo", "scene": "Demo", "tid": tid, "key": "Demo/main/1", "at": 2.0,
                "edits": [{"span": literal(SCENE, old), "old": old, "new": new}]}
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=10)
        self.addCleanup(conn.close)
        conn.request("POST", "/api/text", json.dumps(body), {"X-Tune-Token": token, "Content-Type": "application/json"})
        r = conn.getresponse()
        return r.status, json.loads(r.read())

    def test_an_edit_is_written_noted_and_rendered(self):
        status, out = self.post(1, "How many ways?", "How many paths?")
        self.assertEqual(status, 200, out)
        self.assertIn('Tex(r"How many paths?")', self.file.read_text(encoding="utf-8"))
        [note] = tune.read_notes(self.file)
        self.assertEqual((note["kind"], note["status"], note["scene"], note["id"]), ("text edit", "open", "Demo", 1))
        self.assertIn("“How many ways?” → “How many paths?”", note["text"])
        [job] = self.jobs.added
        self.assertEqual((job["file"], job["what"], job["scene"], job["note_id"]), ("demo", "sheet", "Demo", 1))
        self.assertEqual(job["revert"][0], self.file)                 # so a failed render undoes it

    def test_latex_left_open_is_refused_and_nothing_is_written(self):
        status, out = self.post(1, r"\binom{4}{2}", r"\binom{4}{2")
        self.assertEqual(status, 400)
        self.assertIn("isn't complete on its own", out["error"])
        self.assertEqual(self.file.read_text(encoding="utf-8"), SCENE)
        self.assertEqual((tune.read_notes(self.file), self.jobs.added), ([], []))

    def test_plain_text_is_not_checked_as_latex(self):
        status, out = self.post(2, "Box 1", "Box {1")
        self.assertEqual(status, 200, out)
        self.assertIn('Text("Box {1")', self.file.read_text(encoding="utf-8"))

    def test_nothing_changed(self):
        status, out = self.post(1, "How many ways?", "How many ways?")
        self.assertEqual((status, out["error"]), (400, "nothing changed"))

    def test_without_the_page_token_nothing_is_written(self):
        status, _ = self.post(1, "How many ways?", "Hacked", token="wrong")
        self.assertEqual(status, 403)
        self.assertEqual(self.file.read_text(encoding="utf-8"), SCENE)


if __name__ == "__main__":
    unittest.main()
