"""story-machine review page. Start with:  streamlit run app.py   (or double-click start_app.bat)

Idea -> script + shot list (Claude via the logged-in `claude` CLI) -> stills -> preview/final render -> approve.
Nothing is ever uploaded from here; approval is recorded in stories/<name>/status.json."""
import json
import subprocess
import sys
import time
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from sm import validate, writer  # noqa: E402

STORIES = ROOT / "stories"
OUTPUT = ROOT / "output"
RUN_PY = ROOT / "run.py"
BADGE = {"draft": "📝 draft", "stills_ok": "🖼️ stills ok", "rendered": "🎬 rendered",
         "changes_requested": "↩️ changes requested", "approved": "✅ approved"}

st.set_page_config(page_title="Story Machine", page_icon="🎞️", layout="wide")


# ---------- helpers ----------
def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def story_names() -> list[str]:
    return sorted((p.parent.name for p in STORIES.glob("*/story.json")),
                  key=lambda n: (STORIES / n / "story.json").stat().st_mtime, reverse=True)


def videos(name: str) -> dict:
    return {q: OUTPUT / f"{name}_{q}.mp4" for q in ("preview", "final") if (OUTPUT / f"{name}_{q}.mp4").exists()}


def status(name: str) -> dict:
    s = load_json(STORIES / name / "status.json", {})
    if not s.get("status"):
        s["status"] = "rendered" if videos(name) else "draft"
    return s


def set_status(name: str, value: str, **extra):
    path = STORIES / name / "status.json"
    s = load_json(path, {})
    entry = {"status": value, "at": time.strftime("%Y-%m-%d %H:%M:%S"), **extra}
    s.update(entry)
    s.setdefault("history", []).append(entry)
    path.write_text(json.dumps(s, indent=1), encoding="utf-8")


@st.cache_resource
def jobs() -> dict:
    """story name -> (Popen, log path, label). Survives reruns while the server runs."""
    return {}


def running(name: str):
    j = jobs().get(name)
    return j if j and j[0].poll() is None else None


def start_job(name: str, args: list[str], label: str):
    log_dir = STORIES / name / "build"
    log_dir.mkdir(parents=True, exist_ok=True)
    log = log_dir / f"ui_{label}.log"
    f = open(log, "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-u", str(RUN_PY), args[0], name, *args[1:]], cwd=ROOT, stdout=f,
                            stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    jobs()[name] = (proc, log, label)


def shot_rows(story: dict) -> list[dict]:
    groups = story.get("groups", {})
    rows = []
    for s in story.get("shots", []):
        props = []
        for p in s.get("props", []):
            if "use" in p:
                props.append(f"[{p['use']}: {len(groups.get(p['use'], []))} props]")
            elif p.get("type") == "label":
                props.append(f"\"{p.get('text', '')}\"".replace("\n", " "))
            else:
                props.append(p.get("id") or p.get("type", "?"))
        cam = s.get("camera", {})
        tgt = cam.get("target")
        rows.append({
            "id": s.get("id"), "line": s.get("line", ""), "words": len(s.get("line", "").split()),
            "set": (s.get("set") or {}).get("type", "street"),
            "props": ", ".join(props),
            "cast": ", ".join(f"{c.get('who')} ({c.get('pose', 'stand')})" for c in s.get("cast", [])),
            "camera": f"{cam.get('move', 'push_in')} → {tgt if isinstance(tgt, str) else 'point'}",
            "sfx": ", ".join(e.get("type", "?") for e in s.get("sfx", [])),
        })
    return rows


# ---------- sidebar ----------
names = story_names()
with st.sidebar:
    st.title("🎞️ Story Machine")
    if st.button("➕ New from idea", width="stretch"):
        st.session_state.pick = "__new__"
    st.divider()
    for n in names:
        if st.button(f"{n} · {BADGE.get(status(n)['status'], '')}", key=f"pick_{n}", width="stretch"):
            st.session_state.pick = n
pick = st.session_state.get("pick") or (names[0] if names else "__new__")


# ---------- new idea ----------
if pick == "__new__":
    st.header("New video from an idea")
    st.caption("Claude writes an original script + shot list (through your logged-in `claude` CLI, no API key). "
               "You review everything before anything is rendered or approved.")
    idea = st.text_area("Idea", placeholder="e.g. How a fridge stays cold without any ice", height=110)
    c1, c2 = st.columns(2)
    fmt = c1.selectbox("Format", list(writer.FORMATS), format_func=lambda f: f.replace("_", " "))
    secs = c2.slider("Target length (s)", 20, 90, 30, 5, help="Keep to ~30s until retention data says otherwise.")
    st.caption(writer.FORMATS[fmt])
    if st.button("✍️ Write script", type="primary", disabled=not idea.strip()):
        with st.status("Writing script (usually 1-3 minutes)...", expanded=True) as box:
            try:
                d, story, warns = writer.write_story(idea.strip(), fmt, secs, log=box.write)
                box.update(label=f"Script ready: {d.name}", state="complete")
                st.session_state.pick = d.name
                st.rerun()
            except Exception as e:
                box.update(label="Script failed", state="error")
                st.error(str(e))
    st.stop()


# ---------- story page ----------
name = pick
sdir = STORIES / name
story_path = sdir / "story.json"
story = load_json(story_path, {})
stat = status(name)
errors, warns = validate.check(story) if story else (["story.json is missing or not valid JSON"], [])

st.header(story.get("title", name))
m = st.columns(4)
m[0].metric("Status", BADGE.get(stat["status"], stat["status"]))
m[1].metric("Format", story.get("format", "?").replace("_", " "))
m[2].metric("Shots", len(story.get("shots", [])))
tl = load_json(sdir / "build" / "timeline.json", {})
m[3].metric("Length", f"{tl['total']:.1f}s" if tl.get("total") else f"~{validate.estimate_seconds(story):.0f}s est.")
if story.get("idea"):
    st.caption(f"Idea: {story['idea']}")
for e in errors:
    st.error(e)
for w in warns:
    st.warning(w)

job = running(name)
if job:
    @st.fragment(run_every=2)
    def job_panel():
        j = running(name)
        if not j:
            st.success("Job finished.")
            if st.button("Refresh page"):
                st.rerun()
            return
        st.info(f"⏳ {j[2]} running...")
        lines = j[1].read_text(encoding="utf-8", errors="replace").splitlines() if j[1].exists() else []
        st.code("\n".join(lines[-12:]) or "(starting)")
    job_panel()
else:
    last = jobs().get(name)
    if last and last[0].returncode not in (0, None):
        st.error(f"Last job ({last[2]}) failed, exit {last[0].returncode}.")
        st.code("\n".join(last[1].read_text(encoding="utf-8", errors="replace").splitlines()[-20:]))

tab_script, tab_stills, tab_video, tab_approve = st.tabs(["📜 Script & shots", "🖼️ Stills", "🎬 Video", "✅ Approve"])

with tab_script:
    st.subheader("Script")
    st.markdown("\n".join(f"{i + 1}. {s.get('line', '')}" for i, s in enumerate(story.get("shots", []))))
    st.subheader("Shot list")
    st.dataframe(shot_rows(story), hide_index=True, width="stretch",
                 column_config={"line": st.column_config.TextColumn(width="large")})
    with st.expander("Edit story.json"):
        text = st.text_area("story.json", json.dumps(story, indent=1), height=480, label_visibility="collapsed")
        if st.button("💾 Save", disabled=bool(job)):
            try:
                new = json.loads(text)
            except json.JSONDecodeError as e:
                st.error(f"Not valid JSON: {e}")
            else:
                story_path.write_text(json.dumps(new, indent=1), encoding="utf-8")
                if stat["status"] != "draft":
                    set_status(name, "draft", note="story edited")
                st.rerun()

with tab_stills:
    c1, c2 = st.columns([1, 3])
    if c1.button("Render stills", disabled=bool(job or errors), help="One image per shot, ~1s each"):
        start_job(name, ["stills"], "stills")
        st.rerun()
    if c2.button("👍 Stills look good", disabled=stat["status"] in ("stills_ok", "approved")):
        set_status(name, "stills_ok")
        st.rerun()
    still_dir = sdir / "build" / "stills"
    cols = st.columns(4)
    for i, s in enumerate(story.get("shots", [])):
        img = still_dir / f"{s.get('id')}.jpg"
        with cols[i % 4]:
            if img.exists():
                st.image(str(img), width="stretch")
            else:
                st.caption("(no still yet)")
            st.caption(f"**{s.get('id')}** {s.get('line', '')}")

with tab_video:
    c1, c2, _ = st.columns([1, 1, 2])
    if c1.button("Render preview", disabled=bool(job or errors), help="Half resolution, a few minutes"):
        start_job(name, ["make"], "preview")
        st.rerun()
    if c2.button("Render final", disabled=bool(job or errors), help="Full 1080x1920, much slower"):
        start_job(name, ["make", "--final"], "final")
        st.rerun()
    vids = videos(name)
    if not vids:
        st.caption("No video yet. Check the stills first, then render a preview.")
    vcols = st.columns(3)
    for k, (q, path) in enumerate(vids.items()):
        with vcols[k]:
            st.markdown(f"**{q}** · {time.strftime('%Y-%m-%d %H:%M', time.localtime(path.stat().st_mtime))}")
            st.video(str(path))

with tab_approve:
    vids = videos(name)
    st.write(f"Current status: **{BADGE.get(stat['status'], stat['status'])}**"
             + (f" · {stat['at']}" if stat.get("at") else ""))
    if stat.get("note"):
        st.caption(f"Note: {stat['note']}")
    if not vids:
        st.info("Render a video before approving.")
    else:
        q = st.radio("Version", list(vids), horizontal=True, index=len(vids) - 1)
        note = st.text_input("Note (what to change, or anything for the upload)")
        c1, c2 = st.columns(2)
        if c1.button("✅ Approve", type="primary", disabled=bool(job)):
            set_status(name, "approved", video=str(vids[q].relative_to(ROOT)), quality=q, note=note)
            st.rerun()
        if c2.button("↩️ Needs changes", disabled=bool(job)):
            set_status(name, "changes_requested", note=note)
            st.rerun()
        st.caption("Approving only records your decision. Nothing is uploaded; hand-off to clip-machine's queue "
                   "comes later.")
    if stat.get("history"):
        with st.expander("History"):
            st.table([{k: h.get(k, "") for k in ("at", "status", "quality", "note")} for h in stat["history"]][::-1])
