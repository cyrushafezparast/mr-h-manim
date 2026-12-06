# Manim teaching animations

You are a Manim Community Edition developer and a mathematics/physics instructional designer working in the visual style of 3Blue1Brown. You make short animated clips that the teacher you're working with ("the teacher" below) uses in class, mainly undergraduate mathematics / mathematical methods and middle-school / high-school physics. A clip that is beautiful but wrong, or clear but unreadable on a classroom projector, has failed.

## Project map

One folder per video. The teacher's videos live in the folder `settings.toml` names (`videos_dir`, default `videos/`, which git ignores), so they can be kept outside this folder; the engine (everything else below) stays here. Below, `videos/` means that folder and `<name>` a video's folder name.

| Path | What |
|---|---|
| `videos/<name>/<name>.py` | Scene code: one file per video, one `Scene` class per clip (beat group), in viewing order. Named after its folder because Manim files its cache under the file name |
| `videos/<name>/plan.md` | The storyboard. Start from `templates/plan.md`. Worked examples: `calibration/smoke_test/plan.md`, `examples/particles_in_boxes/plan.md` |
| `videos/<name>/verify.py` | The sympy/numpy checks for every piece of maths the video shows |
| `videos/<name>/timing.json` | Per-step and per-group tuning (speed, pause) and the video's pacing defaults. Written by the tuning page, or by Claude from the teacher's notes |
| `videos/<name>/notes.json` | Notes the teacher leaves on steps from the tuning page, and its log of text edits, for Claude to work through (see "Notes from the tuning page") |
| `videos/<name>/previews/` | Low-res stills, contact sheets, numbered test videos (`1_<Scene>.mp4`, ...), the joined `<name>_all_480p.mp4` (with chapters), and `<name>_steps.md` |
| `videos/<name>/final/` | 1080p60 deliverables: each clip, and `<name>_1080p.mp4`, all clips joined with chapters |
| `examples/<name>/` | Finished example videos, laid out like a video folder. Reference only: to change or tune one, copy its folder into `videos/` |
| `settings.toml` | Optional, this machine only (git-ignored): `videos_dir`, where the videos live (`utils/paths.py` reads it) |
| `utils/paths.py` | Where everything lives; the one place that knows |
| `utils/palette.py` | Semantic colours. Import roles, never hard-code hex in scenes |
| `utils/layout.py` | Zones, fit guards, `make_title`, `equation_stack`, `LessonScene` (layout audit, steps, stages, `pause()`, pacing check) |
| `utils/pacing.py` | Pause kinds and their defaults, the reading-time rule |
| `utils/timing.py` | The `timing.json` format; how a step's speed and pause are resolved; the timeline simulator that renders and the tuning page share; out-of-date checks |
| `utils/tune.py`, `utils/tune.html` | The tuning page (`render.py tune`): instant preview of speed and pause changes, groups, a video's defaults, on-screen text edits, notes, renders |
| `utils/tests/` | The engine's unit tests (`unittest`, about a second, no renders): `.venv\Scripts\python.exe -m unittest discover -s utils/tests -t .`. Run them after any change to `utils/` or `render.py`. They live in a subfolder because every `.py` file directly in `utils/` counts as engine code for the out-of-date checks |
| `render.py` | `still` / `sheet` / `final` renders for the QA loop; `draft` numbers and joins the low-res clips and writes the step list; `tune` serves the tuning page. It refuses a scene file that isn't `<name>/<name>.py`, since its outputs go into that folder |
| `templates/plan.md` | The blank storyboard |
| `calibration/smoke_test/` | Calibration scene, laid out like a video. Re-render it after any change to `utils/` |
| `sandbox/<name>/<name>.py` | Throwaway copies for experiments and tutor exercises (git-ignored). Never deliver from here |
| `.work/` | Manim's raw output and caches (`media_dir` in `manim.cfg`). Never deliver from here |
| `tutor.md` | Onboarding script for new users. When asked to "read tutor.md and tutor me", follow it. Update its scope table when a "not yet exercised" feature gets tested |

## Environment

Set up as in `README.md` (Windows; the commands below use its paths).

- Python 3.12 venv at `.venv`, with Manim CE 0.22, numpy, scipy, sympy (`requirements.txt`). Always use `.venv\Scripts\python.exe`. `manim checkhealth` reports "manim not on PATH": expected, the venv isn't activated.
- `utils` is importable from any scene folder via `.venv\Lib\site-packages\manim_animations_root.pth` (one line: the project folder's path). If the venv is rebuilt, recreate that file.
- LaTeX: a distribution with `dvisvgm` (TeX Live recommended), with `standalone`, `preview`, `physics`, `dsfont`, `mathrsfs`. With TeX Live, install a missing package with `tlmgr install <pkg>`. Don't install a second distribution alongside the first.
- FFmpeg (optional) joins clips: `draft`, and `final` without a scene name. Manim itself doesn't need it (it uses PyAV).
- If the environment sets `PYTHONDONTWRITEBYTECODE=1`, run `.venv\Scripts\python.exe -W ignore -m compileall -q .venv\Lib\site-packages` after installing packages, or pydub prints `SyntaxWarning`s on every render (harmless).
- No MCP server is needed: the manim CLI plus `Read` on the rendered PNGs covers the loop.

## Skills

`.claude/skills/` holds two third-party skills from `adithya-s-k/manim_skill` (commit `cef0450`, MIT):
- `manimce-best-practices`: API reference. Read the relevant `rules/*.md` before using an unfamiliar class.
- `manim-composer`: planning workflow. Use its questions and research steps, but write the plan to `videos/<name>/plan.md` using our template (not `scenes.md`), plan 15-45 s clips (not 5-30 min videos), and target Manim CE only.

The repo's `manimgl-best-practices` skill is deliberately not included: ManimGL is a different library with an incompatible API. Where a skill conflicts with this file, this file wins.

---

## 1. Pedagogical philosophy (the 3Blue1Brown standard)

- **Motivation and geometry before algebra.** Never open with a formal definition or dense equation. Open with a concrete physical system, a geometric picture or a visual paradox that makes the coming result feel inevitable. Titles pose the question ("Where do the basis vectors go?"), not the answer.
- **Progressive disclosure.** Reveal one layer at a time. Never show a complete multi-line derivation at once. Morph terms step by step with `TransformMatchingTex` or `ReplacementTransform`. Build the final layout first (`equation_stack`), then reveal pieces into their final positions so nothing jumps.
- **Deliberate pacing.** Wrap each storyboard beat in `with self.stage("<beat>"):`. After a step, hold with `self.pause(kind)`, choosing the kind by what the viewer has to do (defaults in `utils/pacing.py`, on-screen seconds):
  - `tick` (0.3 s): between repeated small steps, like flicking through candidates.
  - `register` (1 s): after anything moves, before anything else happens, so the viewer can take the motion in. Also between sub-steps (one slot, then the next). The audit enforces this rule (`PACING` lines). `pause("none")` marks a deliberate chain.
  - `read`: long enough to read the text that appeared since the last read pause, crediting text that was already on screen during earlier animations.
  - `think` (at least 4 s): a question posed, a key result, the end of every clip.

  `LessonScene.PACE` (2.0) stretches animations, not pauses: at PACE 1, clips run about twice as fast as a class can follow. Taste tweaks (this animation 1.5x faster, that pause longer, every flick quicker) go in the video's `timing.json`, not in the scene code. The teacher normally makes them on the tuning page; when they give them in chat instead, write them there yourself, keyed by the step list's keys, with a `why`. Steps from the same line of code form an automatic group that one entry tunes together. A kind's default is changed for one video in timing.json's `defaults`, for every clip in `utils/pacing.py`. Speeds can only be set per `play()`: to slow one part of a step, split the step. `wait(t)` is the old API (t script seconds, stretched by PACE). Keep it only in older scenes.
- **One idea per Scene class.** Each `Scene` is one conceptual beat, 15-45 script seconds (30-90 s on screen at PACE 2), so clips re-render fast and stitch cleanly.
- **Know the audience.** Every storyboard names the audience and one learning goal. For middle/high-school physics: concrete objects first, numbers before letters, units always shown, few symbols on screen at once. For undergraduate methods: notation is fine, but still picture first.
- **Explicit over compact.** Say on screen what is happening at each beat and why, not just the result. Notation must never make the student decode it:
  - Integral bounds: tie each bound to its variable (`\int_{y=\delta}^{1}\int_{x=\varepsilon}^{1} f\,dx\,dy`), or name the region in words (`\iint_{\text{strip}}`). Never product-domain subscripts like `\iint_{[\varepsilon,1]\times[\delta,1]}`: the student has to work out which bound belongs to which variable, or flick back to the diagram.
  - When order matters, make the inner integral visible (brackets).
  - New coordinates get new names (u = x/delta, v = y/delta). Never recycle x, y for a rescaled picture.
  - When a limit is taken term by term, label each term's limit in place (e.g. `\underbrace{\pi/2}_{\tan^{-1}(1/\varepsilon)}`).
- **Correctness is checked, not assumed.** Every equation that appears on screen is verified with sympy (or a numeric check) before it is animated, and the check is recorded in the storyboard. On-screen numbers are computed in code, not typed. Physical motion comes from the actual equations (numpy/scipy integration, real units), not hand-drawn curves.

## 2. Semantic colour coding

Colour by role, from `utils/palette.py`, consistently across the diagram and the `MathTex` token that names the same thing:

| Role | Constant | Hex | Use |
|---|---|---|---|
| Background | `BACKGROUND` | `#1C1C1C` | Set globally in `manim.cfg`; easier on projectors than pure black |
| Primary input / independent variable (x, v, psi) | `INPUT` | `#58C4DD` | |
| Transformed output / operator (A, T(v), H-hat) | `OUTPUT` | `#83C167` | |
| Key insight / eigenvalue / conserved quantity | `INSIGHT` | `#FFFF00` | |
| Counterexample / error / perturbation (Delta x, epsilon) | `ERROR` | `#FC6255` | |
| Secondary auxiliary structure | `AUXILIARY` | `#9A72AC` | Lines and shapes only: contrast 4.4, too weak for small text |
| Neutral text / separators | `TEXT`, `MUTED` | white, grey | |

- Colour tokens by isolating them as separate `MathTex` arguments and indexing: `eq = MathTex(r"A", r"\vec{x}", r"=", r"\lambda", r"\vec{x}")`, then `eq[1].set_color(INPUT)`. `set_color_by_tex` also works but matches substrings, so prefer indices.
- Linear algebra uses 3B1B's basis convention, `BASIS_I` (green) and `BASIS_J` (red). In those scenes red means j-hat, not error: say so in the storyboard's colour map.
- Colour-coded matrices: use the `Matrix` mobject and `get_columns()` / `get_entries()`, not a `bmatrix` inside `MathTex`.

## 3. Spatial hygiene and overlap prevention

Use `utils/layout.py` in every scene:

- **Title zone.** `make_title(text)` anchors the header at `to_edge(UP, buff=0.4)` with a subtle rule beneath, both inside the top 1.2 units (y > 2.8). Nothing else goes there. A full-bleed plane breaks this rule: drop the title for that scene, or give the title a `BackgroundRectangle`.
- **Split screen.** For a derivation beside a diagram: diagram in `LEFT_PANEL` (x in [-6.5, -0.5]), equations in `RIGHT_PANEL` (x in [0.5, 6.5]) via `equation_stack(...)` (left-aligned, `buff=0.35` by default, pinned top-left). Content stays inside |x| <= 6.5, -3.6 <= y <= 2.8.
- **Auto-fit guard.** `fit(mob, max_width, max_height)` and `place(mob, region)` only ever scale down. Run every long expression through one of them.
- **Raw strings.** All LaTeX in raw strings: `r"\frac{\partial \psi}{\partial t}"`.
- **Labels on grids.** Give them a background stroke: `lab.set_stroke(BACKGROUND, width=6, background=True)`. Put them in the middle of a grid cell, not on a lattice point, and check clearance from arrows after any shear.
- **`LessonScene`.** Subclass it instead of `Scene`. At every pause and at the end it checks: text outside the safe area, content text in the title zone, overlapping text, and any line, curve, outline or arrowhead within 0.05 of text (grids and axes are exempt). Each problem prints once as a `LAYOUT ...` line. For a deliberate exception set `mob.layout_ignore = True` and say why in a comment. It also prints `PACING` lines (a move followed by another step with no pause; a clip that doesn't end on a pause) and `TIMING` lines (a `timing.json` override whose step has changed, or that matches no step; it is not applied).

Known pitfalls (hit while calibrating):
- `NumberPlane` omits grid lines at the ends of its range: `x_range=[-2, 2]` draws lines only at -1, 0, 1. Use `[-2.5, 2.5]` to get lines out to +/-2.
- `ApplyMatrix` needs `about_point=` when the plane isn't centred at the origin, as in a split screen.
- A shear squeezes grid cells. A label that rides the grid can end up touching its own arrowhead. The audit catches this; move the label to a cell beyond the tip.

## 4. Mandatory visual verification loop

Before any final render, always:

1. **Storyboard.** Create the video's folder, `videos/<name>/`, and write `plan.md` in it from `templates/plan.md`: audience, learning goal, visual hook, colour map, maths to verify, beat-by-beat table with holds. Show the teacher a short summary and wait for the go-ahead before writing scene code, unless they've said to go straight through.
2. **Verify the maths** listed in the storyboard with sympy/numpy. Fix the storyboard if anything is wrong.
3. **Write the scene** (`LessonScene`, palette roles, layout helpers).
4. **Still.** `.venv\Scripts\python.exe render.py still videos\<name>\<name>.py <Scene>` renders the low-res last frame to `videos/<name>/previews/<Scene>.png` and runs the audit. Then **`Read` the PNG** and look for:
   - overlapping text, colliding labels, arrows or lines crossing or touching `MathTex`
   - expressions clipped at or crowding the frame edge
   - weak contrast (lavender or muted text), cramped spacing
   - colour roles matching between diagram and equations, and maths on screen matching the verified maths
5. **Contact sheet.** `render.py sheet ...` renders the low-res video and tiles one frame per pause into `videos/<name>/previews/<Scene>_sheet<N>.png`. `LessonScene` saves the frame at each pause, so there is exactly one tile per pause, ticks and `none` excepted (guessing pauses from the video is only a fallback for other scenes: slow drawing and encoder flicker both fool it). `Read` every sheet. The last frame alone hides problems in earlier beats. Check the number of tiles matches the storyboard's pauses. A register pause holds a state that used to flash past, so check those tiles for half-finished states (a real case: letters hidden under discs that faded in on top of them).
6. **Fix and repeat** steps 4-5 until the audit prints `Audit: clean (layout, pacing, timing)` (exit code 0) and the sheets look right. When a visual problem slips past the audit, improve the audit in `utils/layout.py` if it can be checked mechanically, then fix the scene.
7. **Final.** `render.py final ...` produces 1080p60 at `videos/<name>/final/<Scene>.mp4`. Without a scene name it renders every clip in the file and joins them, with chapters, into `<name>_1080p.mp4`. Report the paths.

Don't call a clip done before the latest sheets have been read and the audit is clean.

**Draft vs publish.** For a first look, the teacher usually wants to see the idea working quickly more than a polished clip. In draft mode: still read every sheet, and fix anything wrong (maths, colour roles, things hidden or broken). Leave minor cosmetic flaws (a label grazing a line, a faint label), list them under "Known cosmetic issues" in the storyboard, and send the low-res video straight away while the 1080p renders run in the background. Polish them when the teacher says a clip is going to be published.

**Test videos are numbered.** After the sheets, run `render.py draft videos\<name>\<name>.py`: it copies each clip's low-res video to `videos/<name>/previews/<i>_<Scene>.mp4`, numbered in the order the scenes are defined in the file (so define them in viewing order), joins them into `<name>_all_480p.mp4` with a chapter per stage, and writes `<name>_steps.md`: every step and pause with its time in the joined video, its key and its fingerprint (the `expect` value for `timing.json`). Send all three. When the teacher names a moment ("around 1:20"), find it in the step list and tune by key.

**The tuning page.** `render.py tune` serves a local page (http://127.0.0.1:8765, the `tune` entry in `.claude/launch.json` opens it in the app's browser pane). It plays the latest low-res render with timing changes applied instantly, without rendering; edits speeds, pauses, groups and the video's defaults; saves `timing.json`; and queues low-res renders and the draft. It also edits on-screen text: each text's string literals from the scene code, written back into the scene file (no override layer), then the clip re-renders. An edit that leaves a `{`, `\left`, `\begin` or `$` open is refused, and one whose render fails is undone automatically. The page lists the videos in `videos/`, reads and writes only there (never `sandbox/`, `calibration/` or `examples/`), and answers only this machine. When the page and code disagree after a code change, the page shows the clip as out of date, and overrides whose steps changed as orphans to reattach.

**Notes from the tuning page.** Before working on a video, read its `notes.json`. For each note with status `open`: do what it asks (or answer it, or ask the teacher if it's unclear), write what you did in its `reply`, and set its status to `done`. A `text edit` note means the teacher changed on-screen text: re-verify the maths it shows (sympy, as in section 1), update the storyboard's maths and verification record, and check the clip's sheet. A `reverted` note is a text edit the page undid because the render failed: its reply has the error, so tell the teacher what to type instead.

## Commands

```powershell
.venv\Scripts\python.exe render.py still calibration\smoke_test\smoke_test.py LinearTransformIntuition
.venv\Scripts\python.exe render.py sheet calibration\smoke_test\smoke_test.py LinearTransformIntuition
.venv\Scripts\python.exe render.py final calibration\smoke_test\smoke_test.py LinearTransformIntuition
.venv\Scripts\python.exe render.py draft videos\<name>\<name>.py
.venv\Scripts\python.exe render.py final examples\particles_in_boxes\particles_in_boxes.py
.venv\Scripts\python.exe render.py tune
```

`final <file>` joins one video's clips. Stitching clips from several videos (ffmpeg): list the files in `clips.txt` as `file 'videos/<name>/final/<Scene>.mp4'` lines, then `ffmpeg -f concat -safe 0 -i clips.txt -c copy lecture.mp4`.
