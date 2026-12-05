"""Where things live.

The engine (utils/, render.py, templates/, calibration/) sits in the project folder. The videos
live in the folder settings.toml names (default: videos/ in the project folder), so they can be
kept anywhere. Each video is a folder holding a scene file with the folder's name and everything
about it:

  <videos>/particles_in_boxes/
    particles_in_boxes.py   the scene code: one Scene class per clip, in viewing order
    plan.md                 the storyboard
    verify.py               the sympy/numpy checks for the maths it shows
    timing.json             pacing tuned on the tuning page (optional)
    notes.json              notes from the tuning page for Claude (optional)
    previews/               low-res stills, contact sheets, numbered clips, draft, step list
    final/                  1080p60 clips and the joined video

The scene file carries the folder's name, not a fixed one like scene.py: Manim files its raw
output and the step records under the file's name, so two videos with the same file name would
overwrite each other's.
"""

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = ROOT / "settings.toml"
WORK = ROOT / ".work"                # Manim's raw output and caches (media_dir in manim.cfg)
SANDBOX = ROOT / "sandbox"           # throwaway experiments, never delivered


def _videos_dir() -> Path:
    """settings.toml's videos_dir: absolute, or relative to the project folder."""
    raw = "videos"
    if SETTINGS.exists():
        # utf-8-sig: some Windows editors save UTF-8 with a byte-order mark, which tomllib rejects
        raw = tomllib.loads(SETTINGS.read_text(encoding="utf-8-sig")).get("videos_dir", raw)
    p = Path(raw).expanduser()
    return (p if p.is_absolute() else ROOT / p).resolve()


VIDEOS = _videos_dir()


def check_scene_file(scene_file: Path) -> str | None:
    """Why scene_file can't be rendered where it is, or None. Its outputs go into its own folder,
    so it must have one: <folder>/<folder>.py."""
    if scene_file.parent.name != scene_file.stem:
        return (f"{shown(scene_file)}: a scene file lives in a folder of its own name "
                f"(here: {shown(scene_file.parent / scene_file.stem / scene_file.name)})")
    return None


def previews_dir(scene_file: Path) -> Path:
    return scene_file.parent / "previews"


def final_dir(scene_file: Path) -> Path:
    return scene_file.parent / "final"


def shown(path: Path) -> str:
    """A path for messages: relative to the project folder when it's inside it."""
    path = Path(path).resolve()
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)
