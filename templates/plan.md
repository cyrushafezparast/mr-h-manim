# <Topic>: storyboard

- **Audience:** <e.g. Year 9 physics / A-level / 1st-year maths methods>. Assumed prior knowledge: <...>
- **Learning goal:** after watching, a student can <observable outcome>.
- **Misconception targeted:** <the specific wrong idea this should dislodge, if any>
- **Scene file:** `videos/<name>/<name>.py` (this plan is `videos/<name>/plan.md`; `<name>` is the video's folder)

## Visual hook
<The concrete system, picture or paradox shown first. No definitions or dense equations here.>

## Colour map
| Role | Colour | What it is in this lesson |
|---|---|---|
| INPUT | blue `#58C4DD` | |
| OUTPUT | green `#83C167` | |
| INSIGHT | yellow `#FFFF00` | |
| ERROR | coral `#FC6255` | |
| AUXILIARY | lavender `#9A72AC` | |

## Maths to verify before animating
<Every equation that appears on screen, and the sympy/numpy check that confirms it.>

## Scenes (one Scene class per beat group, 15-45 s each)

### 1. `<SceneName>` (~N s)
Layout: <full / split: diagram LEFT_PANEL, equations RIGHT_PANEL>

Each beat is one `with self.stage("<beat>"):` block. Pauses are kinds, not seconds (defaults in `utils/pacing.py`): `register` after anything moves, `tick` between repeated small steps, `read` after new text, `think` for a question, a key result and the clip's end.

| # | Beat (stage name) | Animation | Pauses |
|---|---|---|---|
| 1 | | | e.g. register after the move, then read |

### 2. `<SceneName>` ...
