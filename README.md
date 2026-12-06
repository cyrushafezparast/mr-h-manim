# mr-h-manim

Geometry-first teaching animations, made with Manim Community Edition and Claude Code, for undergraduate mathematical methods and middle/high-school physics.

You describe a clip; Claude Code plans it with you, checks its maths, writes the Manim code, and inspects every pause of every render before you see it. You then fine-tune its pacing and wording on a local page, without re-rendering.

## What's here

| Path | What |
|---|---|
| `videos/` | Your videos, one folder each: scene code (`<name>.py`, named after the folder), storyboard (`plan.md`), maths checks (`verify.py`), pacing tuning and notes (`timing.json`, `notes.json`), and renders (`previews/`, `final/`). Git ignores it, so your videos stay out of this repo |
| `examples/` | Finished videos to learn from, laid out the same way (CC BY-NC 4.0, not MIT: see Licence) |
| `utils/` | Colour roles (`palette.py`); screen zones, fit guards, the automatic layout audit and named steps and pauses (`layout.py`); pause kinds and reading time (`pacing.py`); the `timing.json` format and the timeline it gives (`timing.py`); the tuning page (`tune.py`, `tune.html`); where everything lives (`paths.py`) |
| `render.py` | `still` / `sheet` / `final` renders for the visual QA loop; `draft` numbers and joins the low-res clips and lists their steps and pauses; `tune` serves the tuning page |
| `templates/plan.md` | The blank storyboard |
| `calibration/smoke_test/` | A short calibration clip, laid out like a video. Re-render it after changing anything in `utils/` |
| `CLAUDE.md` | The rules Claude follows in this folder: pedagogy, colour, layout, QA loop |
| `tutor.md` | Guided onboarding: open a Claude Code session here and say "Read tutor.md and tutor me" |
| `.claude/skills/` | Two third-party Manim skills from [adithya-s-k/manim_skill](https://github.com/adithya-s-k/manim_skill) (MIT) |

Rendered videos are not committed: `render.py` regenerates each video's `previews/` and `final/`, and Manim's cache in `.work/`. Experiments go in `sandbox/` (also not committed).

## Examples

- **Particles in boxes** (`examples/particles_in_boxes/`): why the number of ways to put n distinguishable particles into boxes is W = n!/(n_1! n_2! ... n_N!), a division rather than a subtraction. Five clips, about 5.3 minutes.
- **A Fubini counterexample** (`examples/fubini_counterexample/`): why the two iterated integrals of f = (x^2 - y^2)/(x^2 + y^2)^2 over the unit square give -pi/4 and +pi/4. The order of integration decides which axis the cut-off corner approaches along, and the thin strip left along that axis keeps its integral as it shrinks. Five clips, about 5.8 minutes.
- **Smoke test** (`calibration/smoke_test/`): basis vectors under a 2x2 matrix, used to calibrate the layout audit.

## Setup (Windows)

Needs [Claude Code](https://claude.com/claude-code), Python 3.12, [uv](https://docs.astral.sh/uv/), and a LaTeX distribution with `dvisvgm` (TeX Live recommended). FFmpeg is optional: it's only used to join clips.

```powershell
uv venv .venv --python 3.12
```

```powershell
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
```

Make `utils` importable from the video folders (one line: this folder's absolute path):

```powershell
Set-Content .venv\Lib\site-packages\manim_animations_root.pth (Get-Location).Path
```

Check that everything works:

```powershell
.venv\Scripts\python.exe render.py still calibration\smoke_test\smoke_test.py LinearTransformIntuition
```

Your videos go in `videos/` by default. To keep them somewhere else (a synced drive, a repo of their own), create `settings.toml` in this folder; it's git-ignored, so it stays on your machine:

```toml
videos_dir = 'D:\Teaching\videos'
```

## Rendering

```powershell
.venv\Scripts\python.exe render.py still examples\particles_in_boxes\particles_in_boxes.py FillTheBoxes
```

A scene file lives in a folder of its own name (`videos/<name>/<name>.py`), and its outputs go into that folder:

- `still`: low-res last frame, written to `previews/<Scene>.png`
- `sheet`: low-res video, with one tile per pause, written to `previews/<Scene>_sheet<N>.png`
- `final`: 1080p60, written to `final/<Scene>.mp4`. Given just the scene file, it renders every clip and joins them into `final/<name>_1080p.mp4`, with a chapter per stage
- `draft` (takes just the scene file): numbers each clip's latest low-res video in viewing order (`previews/1_<Scene>.mp4`, ...), joins them into `previews/<name>_all_480p.mp4` (with chapters), and writes `previews/<name>_steps.md`, every step and pause with its time in the joined video

Each rendering command also runs the audit (layout, pacing, timing overrides) and exits with code 1 if it finds problems.

## Tuning page

```powershell
.venv\Scripts\python.exe render.py tune
```

Serves http://127.0.0.1:8765 (this machine only; `--port` to change it) for the videos in the videos folder. It plays a video's latest low-res renders with pacing changes applied instantly, without rendering: speed and pause per step, groups of steps (automatic: the same line of code), the video's pause defaults. Save writes the video's `timing.json`; the page can then re-render clips and build the draft. It also edits on-screen text (written into the scene code, then the clip re-renders) and keeps notes for Claude in the video's `notes.json`. Standard library only.

To try it on an example, copy the example's folder into `videos/` first: the page only works on your own videos.

## Tests

```powershell
.venv\Scripts\python.exe -m unittest discover -s utils/tests -t .
```

The engine's tests, in `utils/tests/`, cover what needs no rendering, in about a second: pause kinds and the reading-time rule (`pacing.py`); which `timing.json` setting applies to a step, stale and orphaned entries, the timeline on a hand-worked clip, and the out-of-date checks (`timing.py`); the tuning page's text editing, from finding the literals to writing them back and refusing LaTeX left open (`tune.py`, on temporary copies, with renders stubbed); and clip titles and chapter metadata (`render.py`). Standard library `unittest` only. Tests marked `expectedFailure` document known bugs: remove the mark with the fix. Rendering itself is checked by the audit and the contact sheets, as before.

## Licence

MIT: see [LICENSE](LICENSE), except the examples. Each example in `examples/` (its code, storyboard, maths checks and the clips it renders) is [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/): see the `LICENSE` in its folder. The two skills in `.claude/skills/` are third-party, also MIT, by Adithya S Kolavi; each folder keeps its own `LICENSE.txt`.
