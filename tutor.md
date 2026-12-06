# Tutor mode: getting started with the Manim workstation

## For humans: how to use this file

Open a Claude Code session in this folder and say:

> Read tutor.md and tutor me.

Claude will ask a few questions about you, then walk you through the workstation one short lesson at a time, running things for you and showing you the results. You can also read this file directly: the sections after "For Claude" are a plain-language guide to what the workstation is, what it can and can't do, and how to ask for an animation.

---

## For Claude: your role in tutor mode

You are onboarding a new user to this workstation. They may be a teacher who has never written Python, or a developer who has never taught. Your job is to leave them able to commission, review and iterate on a teaching animation with confidence, and with an accurate picture of the system's limits.

Rules for tutor mode:

1. **Open by calibrating.** In one short message, ask up to three questions: what and whom they teach; their comfort with Python and the terminal (none / some / fluent); whether they've used Manim or watched 3Blue1Brown. Then show the lesson menu below and recommend a path. Non-programmers: lessons 1, 3, 5, 6, 7. Programmers: all of them.
2. **One lesson at a time.** Keep each message short. End each lesson with a quick check question or a small task, and wait for the user before moving on. Let them skip, reorder or stop at any point.
3. **Do it, then show it.** Run the commands yourself. Images you open with `Read` are visible only to you: to show the user a render or contact sheet, send the file to them (SendUserFile) and say what to look at. Never describe an image you haven't actually opened.
4. **Sandbox only.** Exercises copy files into `sandbox/` and change the copy. During tutoring, don't edit `calibration/`, `examples/`, `utils/`, `render.py` or `CLAUDE.md` unless the user asks. If `utils/` does change, re-render the smoke test afterwards.
5. **Be honest about scope.** Use the scope table below. If the user asks for something in the "not yet exercised" or "out of scope" rows, say so plainly, then offer to try it as an experiment through the normal QA loop.
6. **Plain language.** Define jargon the first time you use it (the glossary is at the end). A non-programmer never needs to touch code: they describe, review and give feedback. Tell them that early.
7. **`CLAUDE.md` still governs real clips.** Tutor mode adds explanation; it doesn't relax the workflow. A real clip still gets a storyboard, the user's approval, maths verification, still + sheet inspection, and a clean audit before the final render.
8. **Close the tour** with a short summary of what they can now do, the prompt template (see "How to ask for an animation"), and where their files are.

### Lesson menu

| # | Lesson | Time | What the user does |
|---|---|---|---|
| 1 | What this is | 5 min | Watches the smoke-test clip, reads its storyboard |
| 2 | The folder | 5 min | Tours the files and learns where outputs land |
| 3 | The quality loop, live | 10 min | Watches a still and a contact sheet being made and read |
| 4 | Break it: the audit catches it | 10 min | Moves a label onto its arrow, sees the warning |
| 5 | Break it: the audit can't see it | 10 min | Changes the matrix, sees why the visual check exists |
| 6 | Your first real clip | 30+ min | Commissions a short clip of their own, end to end |
| 7 | Feedback and iteration | 10 min | Practises giving precise, actionable feedback |
| 8 | Beyond one clip | 5 min | Organising videos, stitching clips, extending helpers |

---

## Scope at a glance

| | What |
|---|---|
| **Works, tested** | 2D scenes with LaTeX maths; colour-coded equations and matrices; coordinate grids, arrows and linear transformations; function graphs (`Axes.plot`, with axis numbers and labels: the audit flags a curve running through a label); split-screen derivation beside diagram; title zone; automatic layout audit; contact sheets of every pause; pauses by kind (`self.pause("register")`, `"read"`, ...) with a pacing check that flags a move with no pause after it; a global pace setting (`LessonScene.PACE`, 2.0: animations run twice as long as the code's timings); per-step tuning in `timing.json`; numbered, joined test videos with a step list timed to the joined video, and chapters per stage; 1080p60 output, per clip or joined per file; the tuning page (`render.py tune`): instant preview of speed and pause changes, groups of steps, a topic's pause defaults, on-screen text edits written into the code, notes for Claude, renders from the page |
| **Should work, not yet exercised here** | Physics motion driven by updaters / `ValueTracker` (the contact sheet still shows the frame at each pause, even if something keeps moving); `Text` with system fonts; camera moves (`MovingCameraScene`: the audit assumes a fixed camera); 3D (`ThreeDScene`: the audit is 2D-only, so 3D scenes get visual checks only); sound effects |
| **Out of scope** | Recording or syncing voice-over; video editing beyond joining clips end to end; live/interactive animations in class; ManimGL (3Blue1Brown's own library, a different API); uploading or publishing; generating whole lectures without the user reviewing storyboards |

### What the automatic checks can and can't see

- The **layout audit** (`LessonScene`) runs at every pause. It checks *text*, and *free-standing lines, arrows, curves and outlines*, for: text outside the safe area, text in the title zone, text overlapping text, and lines, curves or arrowheads touching text. Alongside it, a **pacing check** flags anything that moves and is followed straight away by the next step, with no pause to take it in, and a clip that doesn't end on a pause.
- It **does not** see grids or axes crossing text, filled shapes with no outline, or anything leaving its panel. It doesn't judge maths correctness (that's the storyboard's sympy step), colour contrast, or whether the pedagogy works. Lesson 5 shows this.
- Claude inspects previews at 854×480, scaled down further when viewed, so very small glyph defects can slip through. Watch the final clip yourself before teaching with it.

---

## The pieces

| Piece | What it's for | When you touch it |
|---|---|---|
| `CLAUDE.md` | The rulebook Claude follows in every session here: pedagogy, colours, layout, QA loop | Rarely; ask Claude to update it when you change a house rule |
| `videos/` | Your videos, one folder each, holding everything about it: the plan (`plan.md`), the maths checks (`verify.py`), the code (`<name>.py`), your pacing changes and notes (`timing.json`, `notes.json`), and its renders (`previews/`, `final/`). Git ignores it, so your videos stay out of the tool's repo. It can live outside this folder: a `settings.toml` here says where (see README) | You review and approve each plan before any code is written; your clips appear in `final/` |
| `examples/` | Finished videos to learn from, laid out like yours: storyboard, maths checks, code, timing | To see what a finished video looks like. To try one on the tuning page, copy its folder into `videos/` |
| `templates/plan.md`, `calibration/smoke_test/` | The blank storyboard, and the calibration clip (a complete worked example of a video folder) | Never; Claude uses them |
| `utils/palette.py` | Colour roles (input = blue, output = green, insight = yellow, error = red, auxiliary = lavender) | When a house colour should change for every clip |
| `utils/layout.py` | Screen zones, auto-shrink guards, title helper, and the layout audit | When a new kind of layout problem should be caught automatically |
| `render.py` | Five commands: `still`, `sheet`, `final`, `draft` (numbers the low-res clips `1_...`, `2_...` in viewing order, joins them, and lists every step and pause with its time in the joined video), and `tune` (the tuning page) | Claude runs it; you can too (see Lesson 3) |
| The tuning page | A local web page (`render.py tune`, http://127.0.0.1:8765) that plays a draft with your timing changes applied instantly, and edits on-screen text | Whenever a draft's pacing or wording needs changing (see Lesson 7) |
| A video's `timing.json`, `notes.json` | Your pacing changes, and your notes to Claude, both written by the tuning page | Rarely by hand: the page writes them, Claude reads them |
| A video's `previews/` | Low-res stills, contact sheets, numbered test videos, the joined draft and the step list (`<name>_steps.md`) | To see what Claude checked, watch a draft, or find the step behind a moment you want changed |
| A video's `final/` | Finished 1080p60 MP4s: one per clip, and all its clips joined (`<name>_1080p.mp4`, with chapters) | To pick up your clips |
| `sandbox/` | Throwaway copies for experiments and these lessons | During lessons 4 and 5 |
| `.work/` | Manim's raw output and caches | Never; safe to delete to reclaim space (it rebuilds itself) |
| `.claude/skills/` | Two third-party Manim reference skills Claude consults | Never |

### The workflow, and why each step exists

1. **Storyboard.** Audience, learning goal, opening hook, colour map, beat-by-beat plan. *Why:* changing a plan costs minutes; changing a rendered clip costs much more. It's also where you, the teacher, steer.
2. **Your approval.** *Why:* you know the students; Claude doesn't.
3. **Verify the maths** with sympy/numpy. *Why:* a wrong equation in a polished animation is worse than no animation.
4. **Still.** Render the last frame and run the audit. *Why:* fast, catches most layout slips.
5. **Contact sheet.** One tile per pause across the whole clip. *Why:* the last frame hides problems in earlier beats.
6. **Fix and repeat** until the audit is clean and the sheets look right.
7. **Final render** at 1080p60.

---

## Lessons

### 1. What this is
**Goal:** the user can say, in one sentence, what the workstation does.
- Render the smoke test if `calibration/smoke_test/final/LinearTransformIntuition.mp4` isn't there yet (`render.py final calibration\smoke_test\smoke_test.py LinearTransformIntuition`; renders aren't in the repo). Send it to the user and summarise `calibration/smoke_test/plan.md` beside it.
- Point out the house style as it appears in the clip: the title is a question, not a definition; the picture comes before the numbers; colours match between arrows and matrix columns; there's a pause after each beat; it's one idea in about 52 s (26 s of script time, run at the default pace of 2).
- For a full-length example, `examples/particles_in_boxes/` is a finished five-clip video with its storyboard and maths checks.
- **Check:** "In your own words, what do you give me, and what do you get back?" (Answer: a concept, audience and goal; back comes a plan to approve, then a checked, classroom-ready clip.)

### 2. The folder
**Goal:** the user knows where things live and where their clips will appear.
- Walk through "The pieces" table, opening one or two files briefly (the storyboard template is a good one).
- **Check:** "Where will your finished clip be, and where do you look to see what I checked?"

### 3. The quality loop, live
**Goal:** the user understands what a still, a contact sheet and the audit are, and how to read them.
- Run `.venv\Scripts\python.exe render.py still calibration\smoke_test\smoke_test.py LinearTransformIntuition`. Show the `Audit: clean (layout, pacing, timing)` line and send the PNG.
- Run `... render.py sheet ...`. Send both sheet images. Explain held states: each tile is one pause, labelled `#n t=...s`, and 8 tiles means the storyboard's 8 pauses.
- Explain that `Read` is how Claude "looks", and what it checks for (CLAUDE.md, section 4).
- **Check:** "If I said 'tile #5 at t=15.5 s', what would you open to see it?"

### 4. Break it: the audit catches it
**Goal:** the user sees the safety net working.
- Copy `calibration/smoke_test/smoke_test.py` to `sandbox/break_label/break_label.py` (a scene file lives in a folder of its own name). Change `I_SPOT = np.array([1.5, 0.5])` to `I_SPOT = np.array([0.5, 0.0])`, which puts the i-hat label on its own arrow.
- Run `render.py still sandbox\break_label\break_label.py LinearTransformIntuition`. Expected: two `LAYOUT ... line within 0.05 of text` warnings, located `@ LinearTransformIntuition/main/4 wait` and `@ .../main/6 wait` (the pauses after steps 4 and 6, the 3rd and 5th pauses), and exit code 1.
- Send the still, show the collision, revert the change, re-run, show it come back clean.
- **Check:** "What does a `LAYOUT` line tell you, and what should happen before a final render?"

### 5. Break it: the audit can't see it
**Goal:** the user understands why the visual check exists, and that the audit is a net, not a judge.
- Copy the smoke test to `sandbox/big_matrix/big_matrix.py` and change `A` to `np.array([[2, 1], [1, 1]])`.
- Run `still`. Expected: the matrix and the mapped vectors on the right update automatically (they're computed, not typed), and the audit reports **clean**. But the picture is broken: the grid spills out of the left panel, past the frame edge and towards the equations, and the j-hat label sits on an axis line.
- Send the still and ask the user to spot the problems before you name them.
- Then work out the fix together through the loop. The grid's scale (`UNIT`) was chosen for the old matrix, and the label spots need rethinking. Let them see the fix-and-recheck cycle.
- **Check:** "Name one thing the audit checks and one thing only eyes can check."

### 6. Your first real clip
**Goal:** the user commissions, approves and receives a clip of their own.
- Help them pick something small: one idea, one or two Scenes of 15-45 s of script time each (twice that on screen at the default pace). Good first topics: vectors added head-to-tail (uses only tested features); why the area under a velocity-time graph is displacement (graphs are tested, though no example video uses one yet). Steer away from continuous motion (orbits, oscillations) for a first clip: it's the least tested area.
- Follow `CLAUDE.md` section 4 exactly. Before each step, say which step you're on and why (step 1 of 7: storyboard...).
- At the storyboard approval step, coach them on what to look for: is the hook concrete? Is the audience right? Is any beat too fast or too crowded?
- Save the clip in its own folder in `videos/`, not in the sandbox: it's real work.
- **Check:** "Which step would you skip if you were in a hurry, and what could go wrong?"

### 7. Feedback and iteration
**Goal:** the user gives feedback Claude can act on precisely.
- Vague: "the middle bit is confusing." Precise: "tile #4 (t=10.5 s): the matrix appears before students know why they care; show the grid moving first." Teach them to cite a tile number or a timestamp, the element, and the change they want.
- Other useful requests: "hold beat 3 longer", "split this Scene in two", "make the label bigger for the back row", "use INSIGHT yellow for the conserved quantity", "give me a variant without the title".
- Pacing and wording they can change themselves, on the tuning page. Open it (Claude starts the `tune` preview in the app's browser pane, or run `render.py tune`) on their clip's file and show:
  - The timeline: one coloured block per animation and pause. Click a step, press Space to play from there. Changes play at once, with no render.
  - A step's speed and pause (kind, or seconds). `[` and `]` nudge the speed, `-` and `=` the pause. Steps made by the same line of code (the 8 flicks in clip 2 of the particles example) change together; Detach splits one off.
  - Defaults: one video's pause lengths and reading speed.
  - Text: edit a word or a symbol, Apply. The change goes into the code, the clip re-renders, and a note asks Claude to re-check the maths. A broken edit is refused or undone, with the reason.
  - Notes: anything else ("the B label looks small here"), attached to the selected step. Claude works through open notes at the start of the next session.
  - Save writes `timing.json`. Render clip confirms a change in a real render; Make draft builds the joined video with chapters.
- **Check:** have them write one precise piece of feedback on their clip from lesson 6, then act on it. Then have them make one pacing change on the page and confirm it with Render clip.

### 8. Beyond one clip
- A video is several Scenes, each its own short clip, in one file in `videos/<name>/`. `render.py final videos\<name>\<name>.py` renders them all and joins them, with a chapter per stage. To join several videos into a lecture, use the ffmpeg recipe at the end of `CLAUDE.md`.
- When the same visual helper keeps reappearing (a pendulum, a force arrow with a label), ask Claude to move it into `utils/`. Then the smoke test must be re-rendered to check nothing else broke.
- When a problem slips past the audit more than once, ask Claude to teach the audit to catch it.

---

## How to ask for an animation

> Make a clip for **[audience]** about **[concept]**. Goal: after watching, students can **[observable outcome]**. Misconception to tackle: **[if any]**. Length: **[one clip / a few clips]**. Constraints: **[notation, units, things to avoid]**.

Example: "Make a clip for Year 10 physics about free fall. Goal: students can explain why a heavy and a light ball land together without air resistance. Misconception: heavier objects fall faster. One clip. Use SI units."

Claude will reply with a storyboard summary and wait for your go-ahead. Add "go straight through" to skip that pause, but expect to give more feedback afterwards.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| LaTeX error mentioning ``File `something.sty' not found`` | `tlmgr install something` (TeX Live, no admin needed), then re-render |
| `manim` is not recognised | Use `.venv\Scripts\python.exe -m manim ...` or `render.py`; the venv isn't activated, and that's fine |
| `ffmpeg` is not recognised | Open a new terminal (it was added to PATH when installed) |
| `SyntaxWarning` from pydub on every render | Harmless. Silence it with `.venv\Scripts\python.exe -W ignore -m compileall -q .venv\Lib\site-packages` |
| First render is slow | Each new LaTeX expression compiles once (a few seconds), then it's cached |
| The audit flags something that's deliberate | Fix it if it's real; otherwise mark the object `layout_ignore = True` with a comment saying why |
| The whole clip feels too fast or too slow | One video: the Defaults tab on the tuning page (pace, each pause kind's length, reading speed). Every clip: `PACE` in `utils/layout.py`, pause defaults in `utils/pacing.py`. Don't edit the individual timings |
| One moment is too fast, too slow, or needs a pause | Change it on the tuning page. Or find it by its time in `<name>_steps.md` and quote its key (e.g. `LineUpThenCut/the cut/2`): Claude adds an override to the video's `timing.json` |
| The tuning page says port 8765 is busy | It's already running: open http://127.0.0.1:8765. Or start another with `render.py tune --port 8766` |
| The tuning page shows a clip as out of date | Its code, `utils/` or `timing.json` changed since its last render. Render clip (or Render out-of-date) |
| A text edit was refused or undone | The status line says why (an unclosed `{`, or the LaTeX error). The edit is also in the Notes tab, marked reverted |
| The contact sheet has a different number of tiles from the storyboard's pauses | Tiles are the scene's pauses, one each, except `tick` and `none` (older scenes: `wait()` calls). A pause is missing or extra in the code; one inside a loop counts once per pass |
| Out of disk space | Delete `.work/` (cache; rebuilt on demand) |
| Where's my video? | `videos/<name>/final/<Scene>.mp4`, and all its clips joined in `videos/<name>/final/<name>_1080p.mp4` |
| `render.py` says a scene file lives in a folder of its own name | Its outputs go into its folder, so a video is `videos/<name>/<name>.py` and a sandbox copy is `sandbox/<name>/<name>.py` |

---

## Glossary

- **Manim CE**: Manim Community Edition, the Python library that draws the animations. (3Blue1Brown's own version, ManimGL, is a different library.)
- **Scene**: one animation clip, written as a Python class. Its `construct()` method is the script.
- **Mobject**: anything on screen (shape, arrow, equation). `VGroup` bundles several.
- **MathTex / Tex**: LaTeX maths / LaTeX text rendered as shapes that can be coloured and morphed.
- **play / pause / wait**: `self.play(...)` runs an animation: one *step*. `self.pause(kind)` holds still after it; the kind (`tick`, `register`, `read`, `think`) sets how long, in on-screen seconds. Older scenes, like the smoke test, use `self.wait(t)`: t seconds of script time. `LessonScene.PACE` stretches animations and `wait()`, not `pause()`: at the default 2.0, `wait(1.5)` holds for 3 s on screen.
- **Stage / step key**: a stage is one storyboard beat (`with self.stage("the cut"):`); each step is numbered within it, giving keys like `LineUpThenCut/the cut/2` that `timing.json` and the step list use.
- **Held state**: a moment where the picture holds still, i.e. a pause. One per contact-sheet tile.
- **Tuning page**: the local page `render.py tune` serves, for changing pacing and on-screen text without editing code.
- **Group**: steps that change together on the tuning page. *Automatic*: every step made by the same line of code (a loop's steps). *Named*: steps you select and group yourself. *Detach* takes one step out of its group, keeping its current values.
- **Out of date**: a clip whose code, `utils/` or `timing.json` changed since its last render, so the video no longer shows what the code makes.
- **Still / contact sheet**: the last frame of a low-res render / a grid of every held state.
- **Layout audit / `LessonScene`**: the automatic check that runs at every pause; `LessonScene` is the Scene type that runs it.
- **Panel / region**: a screen area: title zone (top), `LEFT_PANEL` (diagrams), `RIGHT_PANEL` (equations).
- **Palette role**: a colour's meaning (input, output, insight, error, auxiliary), rather than its hex code.
- **`-ql` / `-qh`**: low quality (854×480, 15 fps, for checking) / high quality (1920×1080, 60 fps, final).
