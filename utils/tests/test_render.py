"""render.py's helpers that need no render: clip titles, chapter metadata (with ffmpeg and the
video reader stubbed), step-list times, and where a scene file must live."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import av

import render


class ClipTitle(unittest.TestCase):
    def test_titles(self):
        for scene, title in (("OrderPicksAPath", "Order picks a path"),
                             ("EachWayCountedTwice", "Each way counted twice"),
                             ("LineUpThenCut", "Line up then cut"),
                             ("TwoBoxesOfTwo", "Two boxes of two"),
                             ("Intro", "Intro"),
                             ("Step2Cut", "Step2 cut"),
                             ("FFTIntro", "FFT intro")):
            with self.subTest(scene=scene):
                self.assertEqual(render.clip_title(scene), title)


class MetadataEscaping(unittest.TestCase):
    """FFmpeg's metadata format: = ; # \\ and newline are escaped with a backslash."""

    def test_special_characters(self):
        self.assertEqual(render._meta("n = 3; #1 \\ x\ny"), "n \\= 3\\; \\#1 \\\\ x\\\ny")

    def test_ordinary_titles_are_unchanged(self):
        self.assertEqual(render._meta("3. Each way counted twice: sort into rows"),
                         "3. Each way counted twice: sort into rows")


class FakeVideo:
    def __init__(self, seconds):
        self.duration = int(seconds * av.time_base)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def steps(*stages):
    """A step record's steps: (stage, start) pairs."""
    return {"steps": [{"stage": s, "start": t} for s, t in stages]}


class Chapters(unittest.TestCase):
    """join_clips: one chapter per stage, timed from the step records, ffmpeg stubbed."""

    def join(self, clips, records, lengths):
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            run = mock.MagicMock()
            with mock.patch.object(render, "WORK", work), \
                    mock.patch.object(render, "load_record", lambda sf, scene, quality: records.get(scene)), \
                    mock.patch("render.shutil.which", lambda name: "ffmpeg"), \
                    mock.patch("render.subprocess.run", run), \
                    mock.patch("av.open", lambda path: FakeVideo(lengths[Path(path).name])), \
                    contextlib.redirect_stdout(io.StringIO()):
                out = render.join_clips(Path("demo/demo.py"), clips, work / "demo_all.mp4", "480p15")
                meta = (work / "demo_all_chapters.txt").read_text(encoding="utf-8")
                listing = (work / "demo_all_clips.txt").read_text(encoding="utf-8")
        return out, meta, listing, run

    def test_a_chapter_per_stage(self):
        clips = [("OrderPicksAPath", Path("1_OrderPicksAPath.mp4")),
                 ("EachWayCountedTwice", Path("2_EachWayCountedTwice.mp4")),
                 ("TheGeneralCount", Path("3_TheGeneralCount.mp4"))]
        records = {"OrderPicksAPath": steps(("set-up", 1.0), ("set-up", 2.0), ("n = 3; #1", 4.5)),
                   "EachWayCountedTwice": steps(("main", 0.0), ("main", 3.0))}     # TheGeneralCount: no record
        lengths = {"1_OrderPicksAPath.mp4": 10.0, "2_EachWayCountedTwice.mp4": 5.0, "3_TheGeneralCount.mp4": 2.5}
        out, meta, listing, run = self.join(clips, records, lengths)
        self.assertEqual(meta.splitlines(), [
            ";FFMETADATA1",
            "[CHAPTER]", "TIMEBASE=1/1000", "START=0", "END=4500",              # the first stage starts the clip
            "title=1. Order picks a path: set-up",
            "[CHAPTER]", "TIMEBASE=1/1000", "START=4500", "END=10000",
            "title=1. Order picks a path: n \\= 3\\; \\#1",
            "[CHAPTER]", "TIMEBASE=1/1000", "START=10000", "END=15000",          # one stage: the clip's title
            "title=2. Each way counted twice",
            "[CHAPTER]", "TIMEBASE=1/1000", "START=15000", "END=17500",
            "title=3. The general count",
        ])
        self.assertEqual(listing, "file '1_OrderPicksAPath.mp4'\nfile '2_EachWayCountedTwice.mp4'\n"
                                  "file '3_TheGeneralCount.mp4'\n")
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[cmd.index("-map_chapters") + 1], "1")
        self.assertEqual(out.name, "demo_all.mp4")

    # BUG: the concat list quotes each path in '...' without escaping a ' inside it, so ffmpeg
    # can't open a clip whose path has one (a videos folder in a user folder named O'Brien, say).
    # FFmpeg's quoting writes ' as '\''. When fixed, remove expectedFailure.
    @unittest.expectedFailure
    def test_a_path_with_an_apostrophe(self):
        clip = Path("D:/O'Brien/videos/demo/previews/1_Demo.mp4")
        _, _, listing, _ = self.join([("Demo", clip)], {}, {"1_Demo.mp4": 1.0})
        self.assertEqual(listing, "file 'D:/O'\\''Brien/videos/demo/previews/1_Demo.mp4'\n")

    def test_without_ffmpeg_nothing_is_joined(self):
        with mock.patch("render.shutil.which", lambda name: None), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertIsNone(render.join_clips(Path("demo/demo.py"), [], Path("x.mp4"), "480p15"))
        self.assertIn("ffmpeg not on PATH", out.getvalue())


class StepListTimes(unittest.TestCase):
    def test_minutes_and_seconds(self):
        self.assertEqual(render.fmt_t(0), "0:00.0")
        self.assertEqual(render.fmt_t(65.3), "1:05.3")
        self.assertEqual(render.fmt_t(600), "10:00.0")

    # BUG: seconds are rounded after splitting off the minutes, so 59.96 s shows as "0:60.0".
    # When fixed, remove expectedFailure.
    @unittest.expectedFailure
    def test_rounding_up_to_the_next_minute(self):
        self.assertEqual(render.fmt_t(59.96), "1:00.0")


class SceneFileHome(unittest.TestCase):
    def test_a_scene_file_lives_in_a_folder_of_its_own_name(self):
        self.assertIsNone(render.check_scene_file(Path("videos/demo/demo.py")))
        self.assertIn("a scene file lives in a folder of its own name",
                      render.check_scene_file(Path("videos/demo/scene.py")))


if __name__ == "__main__":
    unittest.main()
