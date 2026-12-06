"""The tuning page: `render.py tune [scene file]` serves it at http://127.0.0.1:8765.

It plays a clip's latest low-res render with your timing changes applied at once: each step's
animation plays faster or slower (the video's playback rate) and each pause holds its frame for
the new length, using the frame-exact step times LessonScene records. Nothing is rendered until
you ask, and a render only confirms what the preview showed.

On the page: speeds and pause kinds per step, automatic and named groups, the video's defaults
(utils/timing.py describes timing.json), notes for Claude (the video's notes.json), on-screen
text edits (written into the scene file, then the clip re-renders), re-renders, and the draft.

It works on the videos in the videos folder (utils/paths.py), named by their folders. Python
standard library only. It listens on 127.0.0.1 only, and every request that writes needs the
token the page was served with, so another web page can't post to it.
"""

import ast
import datetime as dt
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from utils import pacing, timing
from utils.paths import ROOT, VIDEOS, WORK, shown

PAGE = Path(__file__).with_name("tune.html")
QUALITY = "480p15"
TOKEN = secrets.token_hex(16)
TEXT_CLASSES = {"Tex", "MathTex", "Text", "MarkupText", "SingleStringMathTex"}


def now() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


# ---------------------------------------------------------------- files

def scene_file_of(name: str) -> Path:
    """The scene file of a video the page names: <videos>/<name>/<name>.py. Only videos in the
    videos folder (utils/paths.py), so the page never writes anywhere else."""
    p = (VIDEOS / name / f"{name}.py").resolve()
    if not name or "/" in name or "\\" in name or p.parent.parent != VIDEOS or not p.is_file():
        raise ValueError(f"no video called {name!r} in {shown(VIDEOS)}")
    return p


def video_name(scene_file: Path) -> str:
    return scene_file.parent.name


def video_names() -> list[str]:
    """The videos: folders in the videos folder holding a scene file of their own name."""
    out = []
    for d in sorted(p for p in VIDEOS.iterdir() if p.is_dir()) if VIDEOS.is_dir() else []:
        f = d / f"{d.name}.py"
        try:
            if f.is_file() and timing.scene_order(f.read_text(encoding="utf-8")):
                out.append(d.name)
        except SyntaxError:
            out.append(d.name)                                   # listed, so its error shows when opened
    return out


def latest_video() -> str:
    """The video with the most recent low-res render."""
    best, when = "", -1.0
    for name in video_names():
        d = WORK / "steps" / name / QUALITY
        t = max((p.stat().st_mtime for p in d.glob("*.json")), default=-1.0) if d.exists() else -1.0
        if t > when:
            best, when = name, t
    return best or (video_names() or [""])[0]


def video_path(scene_file: Path, scene: str) -> Path:
    return WORK / "videos" / scene_file.stem / QUALITY / f"{scene}.mp4"


def load_record(scene_file: Path, scene: str) -> dict | None:
    """The clip's low-res step record, or None if it has none from a render since the page existed."""
    p = timing.record_path(scene_file, scene, QUALITY)
    rec = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    return rec if rec and "code_pace" in rec else None


def notes_path(scene_file: Path) -> Path:
    return scene_file.parent / "notes.json"


def read_notes(scene_file: Path) -> list:
    p = notes_path(scene_file)
    return json.loads(p.read_text(encoding="utf-8")).get("notes", []) if p.exists() else []


def write_json(path: Path, data):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def write_notes(scene_file: Path, notes: list):
    write_json(notes_path(scene_file), {
        "about": "Notes from the tuning page (render.py tune) for Claude to work through: status open, "
                 "done or reverted; reply is Claude's answer.",
        "notes": notes})


def write_timing(scene_file: Path, data: dict):
    """Save timing.json (only the sections in use), keeping the previous version in .work."""
    data = timing.normalise(data)
    out = {k: data[k] for k in ("defaults", "steps", "groups", "auto") if data[k]}
    if not data["auto_groups"]:
        out = {"auto_groups": False, **out}
    path = timing.timing_path(scene_file)
    if path.exists():
        hist = WORK / "tune_history" / scene_file.stem
        hist.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, hist / f"{dt.datetime.now():%Y%m%d_%H%M%S}_timing.json")
    write_json(path, out)


# ---------------------------------------------------------------- text in the code

def _node_span(n) -> tuple:
    return (n.lineno, n.end_lineno, n.col_offset, n.end_col_offset)


def _norm(s: str) -> str:
    return " ".join(s.split())


def text_fields(source: str, rec: dict) -> dict:
    """For each text the clip shows: the string literals in the scene code that make it.

    LessonScene records, for each text, the scene-file calls that made it, innermost first
    (e.g. Tex(*parts) in a helper, then self.say(r"...") in construct). The first of those
    with a string literal that is part of the text gives the fields: its positional arguments,
    the literals editable and anything else (an f-string, a variable) shown as code.
    """
    tree = ast.parse(source)
    calls = {_node_span(n): n for n in ast.walk(tree) if isinstance(n, ast.Call)}
    out = {}
    for tid, info in rec.get("texts", {}).items():
        entry = {"editable": False, "fields": [], "line": None}
        text = _norm(info["text"])
        for span in info.get("src", []):
            call = calls.get(tuple(span))
            if call is None:
                continue
            entry["line"] = entry["line"] or call.lineno
            fields, editable = [], False
            for a in call.args:
                if isinstance(a, ast.Constant) and isinstance(a.value, str) and _norm(a.value) and _norm(a.value) in text:
                    fields.append({"span": list(_node_span(a)), "value": a.value})
                    editable = True
                else:
                    fields.append({"code": ast.get_source_segment(source, a)})
            if editable:
                entry.update(editable=True, fields=fields, line=call.lineno)
                break
        out[tid] = entry
    return out


def _literal(value: str, old: str, col: int) -> str:
    """Python source for value, in the style of the literal it replaces (raw strings stay raw;
    a literal split over lines at LaTeX line breaks stays split, with the file's own line endings)."""
    m = re.match(r"([rRuU]*)('''|\"\"\"|'|\")", old.strip())
    raw = bool(m and "r" in m.group(1).lower())
    q = m.group(2) if m and len(m.group(2)) == 1 else '"'
    pieces = [value]
    if "\n" in old and "\\\\" in value:
        pieces = [p for p in re.split(r"(?<=\\\\)", value) if p]
    if raw and all(q not in p and "\n" not in p and not re.search(r"(?<!\\)(\\\\)*\\$", p) for p in pieces):
        lits = [f"r{q}{p}{q}" for p in pieces]
    else:
        lits = [json.dumps(p, ensure_ascii=False) for p in pieces]
    newline = "\r\n" if "\r\n" in old else "\n"
    lit = (newline + " " * col).join(lits)
    if ast.literal_eval(lit if len(lits) == 1 else "(" + lit + ")") != value:
        lit = json.dumps(value, ensure_ascii=False)
    return lit


def _tex_shape(s: str) -> tuple:
    """What must stay balanced in one LaTeX field: braces, \\left/\\right, \\begin/\\end, and $.
    MathTex and Tex join their fields before compiling, so a field left open (\\binom{4}{2)
    swallows its neighbours and still compiles: the render succeeds and the picture is wrong."""
    s = re.sub(r"\\\\", "", s)                               # drop \\ line breaks so \{ \} \$ are seen as escaped
    unescaped = lambda ch: len(re.findall(r"(?<!\\)" + re.escape(ch), s))
    return (unescaped("{") - unescaped("}"),
            len(re.findall(r"\\left(?![a-zA-Z])", s)) - len(re.findall(r"\\right(?![a-zA-Z])", s)),
            len(re.findall(r"\\begin(?![a-zA-Z])", s)) - len(re.findall(r"\\end(?![a-zA-Z])", s)),
            unescaped("$") % 2)


def check_tex_edits(edits: list[dict]):
    """Refuse an edit that leaves a group open (or closes one it didn't open), before anything is
    written. A balanced field always passes, so a broken one can be repaired; an unbalanced one
    passes only if it was unbalanced the same way before (a field split on purpose)."""
    for e in edits:
        new = _tex_shape(e["new"])
        if any(new) and new != _tex_shape(e["old"]):
            raise ValueError(f"“{e['new']}” isn't complete on its own: check its {{ }}, \\left/\\right, "
                             r"\begin/\end and $ pairs. Each box is part of one formula, and an unclosed one "
                             "would swallow the boxes after it.")


def edit_text(scene_file: Path, edits: list[dict]) -> tuple[bytes, bytes]:
    """Replace string literals in the scene file. Each edit: span (of the literal, as text_fields
    gave it), old (its value then) and new. Returns (before, after) bytes. Raises ValueError if a
    literal is no longer where the render saw it."""
    before = scene_file.read_bytes()
    source = before.decode("utf-8")
    tree = ast.parse(source)
    consts = {_node_span(n): n for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    lines = before.split(b"\n")
    starts = [0]
    for ln in lines[:-1]:
        starts.append(starts[-1] + len(ln) + 1)
    todo = []
    for e in edits:
        n = consts.get(tuple(e["span"]))
        if n is None or n.value != e["old"]:
            raise ValueError("the code changed since this clip was rendered: re-render it, then edit")
        a = starts[n.lineno - 1] + n.col_offset
        b = starts[n.end_lineno - 1] + n.end_col_offset
        old_src = before[a:b].decode("utf-8")
        todo.append((a, b, _literal(e["new"], old_src, n.col_offset).encode("utf-8")))
    after = before
    for a, b, lit in sorted(todo, reverse=True):
        after = after[:a] + lit + after[b:]
    ast.parse(after.decode("utf-8"))                     # still valid Python
    scene_file.write_bytes(after)
    return before, after


# ---------------------------------------------------------------- state for the page

def state(scene_file: Path) -> dict:
    data = timing.read_timing(scene_file)
    source = scene_file.read_text(encoding="utf-8")
    clips = []
    for i, scene in enumerate(timing.scene_order(source), start=1):
        rec = load_record(scene_file, scene)
        video = video_path(scene_file, scene)
        clip = {"index": i, "scene": scene, "record": None, "stale": ["never rendered"], "video": None, "texts": {}}
        if rec is not None and video.exists():
            stale = []
            if rec.get("code_hash") != timing.clip_hash(scene_file, scene):
                stale.append("its code changed since the render")
            if rec.get("utils_hash") != timing.utils_hash():
                stale.append("utils/ changed since the render")
            clip.update(record=rec, stale=stale, texts=text_fields(source, rec),
                        video=f"/video?file={video_name(scene_file)}&scene={scene}&v={int(video.stat().st_mtime)}")
        clips.append(clip)
    return {"file": video_name(scene_file), "files": video_names(), "clips": clips, "timing": data,
            "notes": read_notes(scene_file), "defaults": pacing.DEFAULTS, "kinds": list(pacing.KINDS),
            "timing_path": shown(timing.timing_path(scene_file)), "notes_path": shown(notes_path(scene_file))}


def preview(scene_file: Path, data: dict) -> dict:
    """Each rendered clip's timeline under the timing.json the page is editing, counted in 60 fps
    frames like the final; differs says whether it differs from the low-res render."""
    out = {}
    for scene in timing.scene_order(scene_file.read_text(encoding="utf-8")):
        rec = load_record(scene_file, scene)
        if rec is None:
            continue
        tm = timing.Timing(data, rec["code_pace"])
        sim = timing.simulate(rec, tm, fps=60)             # timed like the final, so small changes show
        sim["differs"] = timing.disagreement(rec, timing.simulate(rec, tm)) is not None
        out[scene] = sim
    return out


# ---------------------------------------------------------------- render jobs

def failure_reason(out: str, since: float) -> str | None:
    """Why a render failed, in a line: the first error in the LaTeX log written during the job
    (manim's console copy is wrapped by its logger and buried in a traceback), else Python's
    final exception line."""
    logs = [p for p in (WORK / "Tex").glob("*.log") if p.stat().st_mtime >= since - 1]
    if logs:
        lines = max(logs, key=lambda p: p.stat().st_mtime).read_text(encoding="utf-8", errors="replace").splitlines()
        for i, ln in enumerate(lines):
            if ln.startswith("! "):
                # The next line is the input up to the error, e.g. "<argument> ...raw <g id='unique000'>}\nosuchmacro":
                # its tail, after manim's dvisvgm grouping, is what LaTeX choked on.
                nxt = lines[i + 1] if i + 1 < len(lines) and not lines[i + 1].startswith("l.") else ""
                at = re.sub(r"^<[^>]*>\s*", "", nxt).rsplit(">}", 1)[-1].replace("...", "").strip()
                return f"LaTeX error: {ln[2:].rstrip('.')}" + (f", at “{at[-40:]}”" if at else "")
    errors = re.findall(r"^\w+(?:Error|Exception): .*$", out, re.M)
    return errors[-1] if errors else None


class Jobs:
    """Renders run one at a time, in the order asked for."""

    def __init__(self):
        self.lock = threading.Lock()
        self.jobs = []
        self.wake = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()

    def add(self, file: str, what: str, scene: str | None = None, revert=None, note_id=None) -> dict:
        with self.lock:
            job = {"id": len(self.jobs) + 1, "file": file, "what": what, "scene": scene, "state": "queued",
                   "log": "", "added": time.time(), "revert": revert, "note_id": note_id}
            self.jobs.append(job)
        self.wake.set()
        return job

    def public(self) -> list:
        with self.lock:
            return [{k: v for k, v in j.items() if k != "revert"} for j in self.jobs[-20:]]

    def _run(self):
        while True:
            self.wake.wait()
            with self.lock:
                job = next((j for j in self.jobs if j["state"] == "queued"), None)
                if job is None:
                    self.wake.clear()
                    continue
                job["state"] = "running"
            try:
                self._do(job)
            except Exception:                                    # keep the worker alive; show the error
                job["state"], job["log"] = "failed", traceback.format_exc()

    def _do(self, job):
        cmd = [sys.executable, "render.py", job["what"], str(scene_file_of(job["file"]))] + ([job["scene"]] if job["scene"] else [])
        env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        started = time.time()
        p = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        out = p.stdout + p.stderr
        failed = "manim failed" in out or "Traceback" in out or p.returncode not in (0, 1)
        keep = [ln for ln in out.splitlines() if ln.startswith(("LAYOUT", "PACING", "TIMING", "WARNING", "Audit",
                                                                "SHEET", "JOINED", "DRAFT", "STEPS", "HELD"))]
        job["log"] = "\n".join(keep)
        if failed:
            reason = failure_reason(out, started)
            job["log"] = (reason or "\n".join(out.splitlines()[-25:])) + ("\n" + job["log"] if job["log"] else "")
        job["state"] = "failed" if failed else "done"
        if failed and job["revert"]:
            self._revert(job)

    def _revert(self, job):
        """A text edit whose render failed (usually a LaTeX error): put the code back."""
        path, before, after = job["revert"]
        if path.read_bytes() == after:
            path.write_bytes(before)
            job["log"] = "Your text edit was undone because the clip no longer renders. " + job["log"]
            notes = read_notes(path)
            for n in notes:
                if n.get("id") == job["note_id"]:
                    n["status"] = "reverted"
                    n["reply"] = "The render failed, so the page undid this edit. Render log:\n" + job["log"][-1500:]
            write_notes(path, notes)


JOBS = Jobs()


# ---------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    server_version = "tune/1"

    def log_message(self, fmt, *args):                          # quiet: the page shows what matters
        pass

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def _send(self, code, body: bytes, ctype="application/json; charset=utf-8", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def _error(self, msg, code=400):
        self._json({"error": msg}, code)

    def do_GET(self):
        if not self._host_ok():
            return self._error("bad host", 403)
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path == "/":
                html = PAGE.read_text(encoding="utf-8").replace("__TOKEN__", TOKEN)
                html = html.replace("__START_FILE__", json.dumps(self.server.start_file))
                return self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")
            if u.path == "/api/state":
                return self._json(state(scene_file_of(q["file"])))
            if u.path == "/api/files":
                return self._json({"files": video_names()})
            if u.path == "/api/jobs":
                return self._json({"jobs": JOBS.public()})
            if u.path == "/video":
                return self._video(video_path(scene_file_of(q["file"]), q["scene"]))
        except (KeyError, ValueError) as e:
            return self._error(str(e))
        self._error("not found", 404)

    do_HEAD = do_GET

    def _video(self, path: Path):
        """The clip's low-res video, with byte ranges (browsers seek with them)."""
        if not path.exists():
            return self._error("no video", 404)
        size = path.stat().st_size
        rng = self.headers.get("Range")
        start, end = 0, size - 1
        m = re.match(r"bytes=(\d*)-(\d*)", rng or "")
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else size - 1
            else:
                start = size - int(m.group(2))
            end = min(end, size - 1)
        with path.open("rb") as f:
            f.seek(start)
            body = f.read(end - start + 1)
        headers = {"Accept-Ranges": "bytes"}
        if m:
            headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        self._send(206 if m else 200, body, "video/mp4", headers)

    def do_POST(self):
        if not self._host_ok() or self.headers.get("X-Tune-Token") != TOKEN:
            return self._error("forbidden", 403)
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            sf = scene_file_of(body["file"])
            if self.path == "/api/preview":
                return self._json(preview(sf, body["timing"]))
            if self.path == "/api/save":
                write_timing(sf, body["timing"])
                return self._json({"ok": True, "timing": timing.read_timing(sf)})
            if self.path == "/api/notes":
                write_notes(sf, body["notes"])
                return self._json({"ok": True})
            if self.path == "/api/render":
                what = body.get("what", "sheet")
                if what not in ("sheet", "draft"):
                    return self._error("unknown job")
                scenes = body.get("scenes") or [None]
                return self._json({"jobs": [JOBS.add(video_name(sf), what, s) for s in scenes]})
            if self.path == "/api/text":
                return self._text(sf, body)
        except (KeyError, ValueError, json.JSONDecodeError) as e:
            return self._error(str(e))
        self._error("not found", 404)

    def _text(self, sf: Path, body: dict):
        edits = [e for e in body["edits"] if e["new"] != e["old"]]
        if not edits:
            return self._error("nothing changed")
        rec = load_record(sf, body["scene"]) or {}
        cls = rec.get("texts", {}).get(str(body.get("tid")), {}).get("class")
        if cls not in ("Text", "MarkupText"):                    # LaTeX, or unknown: check
            check_tex_edits(edits)
        before, after = edit_text(sf, edits)
        notes = read_notes(sf)
        note = {
            "id": max([n.get("id", 0) for n in notes] + [0]) + 1, "created": now(), "kind": "text edit",
            "scene": body["scene"], "key": body.get("key"), "at": body.get("at"),
            "text": "Text edited on the page: " + "; ".join(f"“{e['old']}” → “{e['new']}”" for e in edits)
                    + ". Check the maths still holds, and update the storyboard.",
            "status": "open", "reply": "",
        }
        notes.append(note)
        write_notes(sf, notes)
        job = JOBS.add(video_name(sf), "sheet", body["scene"], revert=(sf, before, after), note_id=note["id"])
        return self._json({"ok": True, "job": {k: v for k, v in job.items() if k != "revert"}, "note": note})


def serve(scene_file: Path | None, port: int = 8765):
    if not PAGE.exists():
        sys.exit(f"missing {PAGE}")
    start = latest_video()
    if scene_file:
        start = video_name(scene_file)
        try:
            scene_file_of(start)
        except ValueError:
            sys.exit(f"the tuning page works on the videos in {shown(VIDEOS)}, not {shown(scene_file)}")
    try:
        httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError as e:
        sys.exit(f"port {port} is busy ({e}): is the page already running? Try --port {port + 1}")
    httpd.start_file = start
    url = f"http://127.0.0.1:{port}/"
    print(f"Tuning page: {url}  (Ctrl+C stops it)", flush=True)
    if os.environ.get("TUNE_OPEN_BROWSER"):
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
