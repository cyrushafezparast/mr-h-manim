"""Render helper for the visual QA loop and final output.

A scene file lives in a folder of its own name (videos/<name>/<name>.py; see utils/paths.py),
and its outputs go into that folder. Run from the project root with the venv's Python:

  .venv\\Scripts\\python.exe render.py still calibration\\smoke_test\\smoke_test.py LinearTransformIntuition
      Low-res (-ql) last frame -> <folder>/previews/<Scene>.png

  .venv\\Scripts\\python.exe render.py sheet calibration\\smoke_test\\smoke_test.py LinearTransformIntuition
      Low-res video, then one tile per held state (every pause) -> <folder>/previews/<Scene>_sheet<N>.png

  .venv\\Scripts\\python.exe render.py final calibration\\smoke_test\\smoke_test.py LinearTransformIntuition
      1080p60 (-qh) -> <folder>/final/<Scene>.mp4. Without a scene: every clip in the file,
      in order, then joined into <folder>/final/<name>_1080p.mp4 with chapters.

  .venv\\Scripts\\python.exe render.py draft examples\\particles_in_boxes\\particles_in_boxes.py
      No rendering: copies each scene's latest low-res video (from `sheet`) to
      <folder>/previews/<i>_<Scene>.mp4, numbered in the order the file defines the scenes,
      joins them into <folder>/previews/<name>_all_480p.mp4, and lists every step and pause
      with its time in that video: <folder>/previews/<name>_steps.md

  .venv\\Scripts\\python.exe render.py tune [videos\\<name>\\<name>.py]
      The tuning page (utils/tune.py) at http://127.0.0.1:8765: preview speed and pause changes
      instantly, group steps, edit on-screen text, leave notes, re-render clips.

Joined videos have a chapter per stage ("3. Each way counted twice: sort into rows"), so a
player such as VLC can jump to one.

Every rendering command prints the LessonScene audit ("LAYOUT", "PACING" and "TIMING"
lines) and exits 1 if there were any problems, after still writing its output.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from itertools import groupby
from pathlib import Path

from utils import timing
from utils.paths import ROOT, WORK, check_scene_file, final_dir, previews_dir, shown

TILES_PER_SHEET = 6   # 2 columns x 3 rows of 854x480 tiles
COLUMNS = 2


def run_manim(flags: list[str], scene_file: Path, scene: str) -> list[str]:
    """Run manim, stream its output, return the LAYOUT lines. Exit on render failure."""
    cmd = [sys.executable, "-m", "manim", "render", "--progress_bar", "none", *flags, str(scene_file), scene]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "COLUMNS": "160"}
    proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace")
    layout = []
    for line in proc.stdout:
        sys.stdout.write(line)
        if line.startswith(("LAYOUT", "PACING", "TIMING")):
            layout.append(line.rstrip())
    if proc.wait() != 0:
        sys.exit(f"\nmanim failed (exit {proc.returncode})")
    return layout


def newest(pattern_dir: Path, pattern: str) -> Path:
    files = sorted(pattern_dir.glob(pattern), key=lambda p: p.stat().st_mtime)
    if not files:
        sys.exit(f"no output matching {pattern_dir / pattern}")
    return files[-1]


def cmd_still(scene_file: Path, scene: str) -> list[str]:
    layout = run_manim(["-ql", "-s", "--format=png"], scene_file, scene)
    src = newest(WORK / "images" / scene_file.stem, f"{scene}*.png")
    dest = previews_dir(scene_file) / f"{scene}.png"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    print(f"\nSTILL {dest}")
    return layout


def held_states(video: Path, min_hold_s: float = 0.4):
    """Frames where the picture stays still for >= min_hold_s: one per pause.

    Returns [(t_seconds, PIL.Image)], always ending with the last frame. Skips blank
    frames and consecutive near-duplicates. Falls back to evenly spaced frames when the
    scene never holds still (e.g. a continuously running simulation).
    """
    import av
    import numpy as np

    def small(frame):
        # Subsampled on purpose: it filters the encoder's flicker in still frames (~30 pixels,
        # up to 20 grey levels). LessonScene videos don't use this: they record their pauses.
        return frame.to_ndarray(format="gray")[::4, ::4].astype(np.int16)

    def changed(a, b):
        # Animations often touch only a sliver of the frame, so a mean difference is
        # useless; held frames decode identically, so any real pixel change counts.
        return np.count_nonzero(np.abs(a - b) > 10) >= 3

    held, kept_small = [], []

    def keep(t, img, sm):
        if sm.std() < 1.0:                                   # blank background
            return
        if kept_small and not changed(sm, kept_small[-1]):
            return                                           # same picture as last tile
        held.append((t, img))
        kept_small.append(sm)

    with av.open(str(video)) as c:
        stream = c.streams.video[0]
        fps = float(stream.average_rate)
        min_frames = max(2, round(min_hold_s * fps))
        run, prev = 1, None                                  # prev = (t, image, small)
        n = 0
        for n, frame in enumerate(c.decode(stream), start=1):
            cur = ((n - 1) / fps, frame.to_image(), small(frame))
            if prev is not None:
                if not changed(cur[2], prev[2]):
                    run += 1
                else:
                    if run >= min_frames:
                        keep(*prev)
                    run = 1
            prev = cur
        if prev is not None:
            keep(*prev)                                      # always show the final state

    if len(held) >= 2:
        return held
    # Fallback: never held still. Take 6 evenly spaced frames.
    picks = {round(i * (n - 1) / 5) for i in range(6)}
    out = []
    with av.open(str(video)) as c:
        for i, frame in enumerate(c.decode(c.streams.video[0])):
            if i in picks:
                out.append((i / fps, frame.to_image()))
    return out


def contact_sheets(states, dest_stem: Path) -> list[Path]:
    from PIL import Image, ImageDraw, ImageFont

    w, h = states[0][1].size
    gap = 8
    try:
        font = ImageFont.load_default(size=22)
    except TypeError:                                        # Pillow < 10.1
        font = ImageFont.load_default()
    paths = []
    for s in range(0, len(states), TILES_PER_SHEET):
        chunk = states[s:s + TILES_PER_SHEET]
        rows = -(-len(chunk) // COLUMNS)
        sheet = Image.new("RGB", (COLUMNS * w + (COLUMNS + 1) * gap, rows * h + (rows + 1) * gap), "#606060")
        draw = ImageDraw.Draw(sheet)
        for k, (t, img) in enumerate(chunk):
            x = gap + (k % COLUMNS) * (w + gap)
            y = gap + (k // COLUMNS) * (h + gap)
            sheet.paste(img.convert("RGB"), (x, y))
            label = f"#{s + k + 1}  t={t:.1f}s"
            box = draw.textbbox((x + 8, y + 6), label, font=font)
            draw.rectangle((box[0] - 4, box[1] - 3, box[2] + 4, box[3] + 3), fill="#000000")
            draw.text((x + 8, y + 6), label, fill="#FFFFFF", font=font)
        path = dest_stem.with_name(f"{dest_stem.name}_sheet{s // TILES_PER_SHEET + 1}.png")
        sheet.save(path)
        paths.append(path)
    return paths


def recorded_holds(holds_dir: Path):
    """Frames LessonScene saved at each pause (ticks excepted): [(t_seconds, PIL.Image)], in order."""
    from PIL import Image
    files = sorted(holds_dir.glob("*.png"))
    return [(float(f.stem.split("_")[1]), Image.open(f).copy()) for f in files]


def cmd_sheet(scene_file: Path, scene: str) -> list[str]:
    holds_dir = WORK / "holds" / scene_file.stem / scene
    if holds_dir.exists():
        shutil.rmtree(holds_dir)
    holds_dir.mkdir(parents=True)
    os.environ["LESSON_HOLDS_DIR"] = str(holds_dir)          # LessonScene saves a frame per pause here
    layout = run_manim(["-ql"], scene_file, scene)
    video = WORK / "videos" / scene_file.stem / "480p15" / f"{scene}.mp4"
    if not video.exists():
        sys.exit(f"expected video not found: {video}")
    out_dir = previews_dir(scene_file)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob(f"{scene}_sheet*.png"):
        old.unlink()                                         # stale sheets from a longer earlier render
    # Exact pauses from the scene itself; guessing them from the video is only the fallback
    # (non-LessonScene videos), since slow drawing and encoder flicker both fool it.
    states = recorded_holds(holds_dir) or held_states(video)
    paths = contact_sheets(states, out_dir / scene)
    print(f"\nHELD STATES {len(states)}: " + ", ".join(f"{t:.1f}s" for t, _ in states))
    for p in paths:
        print(f"SHEET {p}")
    return layout


def cmd_final(scene_file: Path, scene: str) -> list[str]:
    layout = run_manim(["-qh"], scene_file, scene)
    src = WORK / "videos" / scene_file.stem / "1080p60" / f"{scene}.mp4"
    if not src.exists():
        sys.exit(f"expected video not found: {src}")
    dest = final_dir(scene_file) / f"{scene}.mp4"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    print(f"\nFINAL {dest}")
    return layout


def scene_order(scene_file: Path) -> list[str]:
    """Scene classes (those defining construct) in the order the file defines them."""
    return timing.scene_order(scene_file.read_text(encoding="utf-8"))


def load_record(scene_file: Path, scene: str, quality: str) -> dict | None:
    path = timing.record_path(scene_file, scene, quality)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def warn_if_stale(scene_file: Path, scene: str, quality: str, what: str):
    why = timing.staleness(scene_file, load_record(scene_file, scene, quality))
    if why:
        print(f"WARNING {scene}: {what} is out of date ({'; '.join(why)})")


def clip_title(scene: str) -> str:
    """EachWayCountedTwice -> Each way counted twice; OrderPicksAPath -> Order picks a path."""
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", scene).split()
    return " ".join([words[0]] + [w.lower() for w in words[1:]])


def _meta(text: str) -> str:
    return re.sub(r"([=;#\\\n])", r"\\\1", text)


def _concat_path(path: Path) -> str:
    """A path quoted for ffmpeg's concat list: inside '...' only ' is special, written '\\''."""
    return "'" + path.as_posix().replace("'", "'\\''") + "'"


def join_clips(scene_file: Path, clips: list[tuple[str, Path]], out: Path, quality: str) -> Path | None:
    """Join clips (scene, video) into out, with a chapter per stage, timed from the step records."""
    import av
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("ffmpeg not on PATH: clips written, not joined")
        return None
    chapters, offset = [], 0.0
    for i, (scene, video) in enumerate(clips, start=1):
        with av.open(str(video)) as c:
            length = c.duration / av.time_base
        rec = load_record(scene_file, scene, quality)
        stages = []
        for stage, steps in groupby((rec or {}).get("steps", []), key=lambda st: st["stage"]):
            stages.append((stage, next(steps)["start"]))
        title = f"{i}. {clip_title(scene)}"
        if len(stages) <= 1:
            chapters.append((offset, title))
        else:
            for k, (stage, start) in enumerate(stages):
                chapters.append((offset + (0.0 if k == 0 else start), f"{title}: {stage}"))
        offset += length
    meta = [";FFMETADATA1"]
    for k, (start, title) in enumerate(chapters):
        end = chapters[k + 1][0] if k + 1 < len(chapters) else offset
        meta += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={round(start * 1000)}", f"END={round(end * 1000)}",
                 f"title={_meta(title)}"]
    stem = out.stem
    listing = WORK / f"{stem}_clips.txt"
    listing.write_text("".join(f"file {_concat_path(v)}\n" for _, v in clips), encoding="utf-8")
    meta_file = WORK / f"{stem}_chapters.txt"
    meta_file.write_text("\n".join(meta) + "\n", encoding="utf-8")
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
                    "-i", str(meta_file), "-map", "0", "-map_metadata", "1", "-map_chapters", "1", "-c", "copy",
                    str(out)], check=True)
    print(f"JOINED {out} ({len(chapters)} chapter{'s' if len(chapters) != 1 else ''})")
    return out


def cmd_draft(scene_file: Path, scene: str | None) -> list[str]:
    """Copy each scene's latest low-res video (from `sheet`) as <i>_<Scene>.mp4, in file order, and join them."""
    src_dir = WORK / "videos" / scene_file.stem / "480p15"
    out_dir = previews_dir(scene_file)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("[0-9]*_*.mp4"):
        old.unlink()                                         # numbering may have changed since last time
    clips = []
    for i, name in enumerate(scene_order(scene_file), start=1):
        src = src_dir / f"{name}.mp4"
        if not src.exists():
            sys.exit(f"no low-res video for {name}: run `render.py sheet {shown(scene_file)} {name}` first")
        warn_if_stale(scene_file, name, "480p15", "its low-res video")
        dest = out_dir / f"{i}_{name}.mp4"
        shutil.copy2(src, dest)
        clips.append(dest)
        print(f"DRAFT {dest}")
    joined = out_dir / f"{scene_file.stem}_all_480p.mp4"
    if join_clips(scene_file, [(c.stem.split("_", 1)[1], c) for c in clips], joined, "480p15"):
        print(f"STEPS {write_step_list(scene_file, clips)}")
    return []


def cmd_final_all(scene_file: Path) -> list[str]:
    """Every clip of the file at 1080p60, in order, then joined with chapters."""
    layout, clips = [], []
    for name in scene_order(scene_file):
        layout += cmd_final(scene_file, name)
        clips.append((name, final_dir(scene_file) / f"{name}.mp4"))
    joined = final_dir(scene_file) / f"{scene_file.stem}_1080p.mp4"
    for name, _ in clips:
        warn_if_stale(scene_file, name, "1080p60", "its final")
    join_clips(scene_file, clips, joined, "1080p60")
    return layout


def fmt_t(t: float) -> str:
    """m:ss.s, rounded to tenths before splitting off the minutes (59.96 s is 1:00.0, not 0:60.0)."""
    m, tenths = divmod(round(t * 10), 600)
    return f"{m}:{tenths // 10:02d}.{tenths % 10}"


def write_step_list(scene_file: Path, clips: list[Path]) -> Path:
    """Every step and pause of the numbered clips, timed in the joined draft, as markdown."""
    import av

    steps_dir = WORK / "steps" / scene_file.stem / "480p15"
    stem = scene_file.stem
    lines = [
        f"# {stem}: steps and pauses",
        "",
        f"Times are in the joined draft `{stem}_all_480p.mp4`, with the time within the clip in brackets.",
        "Each row is one step (one `play()`) and the pause after it. A step's key is `<Scene>/<stage>/<step>`,",
        "e.g. `LineUpThenCut/the cut/2`: quote it to change that step.",
        "",
        "- **animation**: what the step plays. This is the `expect` value for an override in `timing.json`.",
        "  **moves**: something already on screen moved, so the step needs a pause after it.",
        "- **anim s**: on-screen seconds (script run_time x PACE / speed).",
        "- **pause**: its kind (`utils/pacing.py`); a read pause shows how many words and maths symbols it allows for.",
        "- `*`: set in this video's `timing.json`, not by the scene code.",
        "",
    ]
    offset = 0.0
    for i, clip in enumerate(clips, start=1):
        name = clip.stem.split("_", 1)[1]
        with av.open(str(clip)) as c:
            video_s = c.duration / av.time_base
        lines.append(f"## {i}. {name} ({fmt_t(offset)} to {fmt_t(offset + video_s)})")
        lines.append("")
        data_path = steps_dir / f"{name}.json"
        if not data_path.exists():
            lines += ["No step record: re-run `render.py sheet` for this scene.", ""]
            offset += video_s
            continue
        data = json.loads(data_path.read_text(encoding="utf-8"))
        if abs(data["duration"] - video_s) > 0.15:
            print(f"WARNING {name}: step record says {data['duration']:.2f} s, video is {video_s:.2f} s: re-run sheet for it")
        for stage, steps in groupby(data["steps"], key=lambda s: s["stage"]):
            lines += [f"### {stage}", "",
                      "| at | step | animation | anim s | speed | pause | pause s | new text |",
                      "|---|---|---|---|---|---|---|---|"]
            for s in steps:
                p = s["pause"] or {}
                kind = p.get("kind", "")
                if p.get("units") is not None:
                    kind += f" ({p['units']})"
                if p.get("set_by") == "timing.json":
                    kind += " *"
                anim = f"`{s['fingerprint']}`" + (" **moves**" if s["moves"] else "")
                speed = f"{s['speed']:g}" + (" *" if "speed" in s.get("fields", {}) else "")
                text = s["text"].replace("`", "'").replace("|", "/")
                text = text if len(text) <= 60 else text[:57] + "..."
                secs = f"{p['seconds']:.1f}" if p else ""
                lines.append(f"| {fmt_t(offset + s['start'])} ({fmt_t(s['start'])}) | {s['n']} | {anim} | "
                             f"{s['anim']:.1f} | {speed} | {kind} | {secs} | {text} |")
            lines.append("")
        offset += video_s
    path = previews_dir(scene_file) / f"{stem}_steps.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main():
    # Manim's output is UTF-8 (PYTHONIOENCODING in run_manim). Redirected to a file on Windows, our
    # stdout would be cp1252 and fail on the first character outside it, hiding manim's output.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["still", "sheet", "final", "draft", "tune"])
    ap.add_argument("scene_file", type=Path, nargs="?")
    ap.add_argument("scene", nargs="?", help="scene class (draft takes every scene in the file; so does final without one)")
    ap.add_argument("--port", type=int, default=8765, help="tune: the page's port")
    a = ap.parse_args()
    scene_file = None
    if a.scene_file is not None:
        scene_file = (ROOT / a.scene_file).resolve() if not a.scene_file.is_absolute() else a.scene_file
        if not scene_file.exists():
            sys.exit(f"no such file: {scene_file}")
        if problem := check_scene_file(scene_file):
            sys.exit(problem)
    if a.mode == "tune":
        from utils import tune
        tune.serve(scene_file, a.port)
        return
    if scene_file is None:
        sys.exit(f"{a.mode} needs a scene file")
    if a.mode in ("still", "sheet") and not a.scene:
        sys.exit(f"{a.mode} needs a scene class name")

    if a.mode == "final" and not a.scene:
        layout = cmd_final_all(scene_file)
    else:
        modes = {"still": cmd_still, "sheet": cmd_sheet, "final": cmd_final, "draft": cmd_draft}
        layout = modes[a.mode](scene_file, a.scene)
    if a.mode == "draft":
        return

    if layout:
        print(f"\n{len(layout)} AUDIT PROBLEM(S):")
        print("\n".join(layout))
        sys.exit(1)
    print("\nAudit: clean (layout, pacing, timing)")


if __name__ == "__main__":
    main()
