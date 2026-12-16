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
from sm import comfy, model_server, models, monitor, validate, writer  # noqa: E402

MODEL_JOB = "__models__"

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
    jobs()[name] = (proc, log, label, time.time())


def stop_job(name: str):
    """Kill a story's background job and everything it started (Blender, autorig)."""
    j = running(name)
    if not j:
        return
    subprocess.run(["taskkill", "/PID", str(j[0].pid), "/T", "/F"], capture_output=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        j[0].wait(timeout=15)                     # files must be released before the folder can be deleted
    except subprocess.TimeoutExpired:
        j[0].kill()


def discard_story(name: str):
    from sm import cleanup
    stop_job(name)
    jobs().pop(name, None)
    cleanup.discard(name, log=st.toast)
    cleanup.sweep(log=lambda m: None)
    st.session_state.pick = None


RIG_CHOICES = {"none": "Don't rig", **models.RIGGERS}


def rig_args(choice: str) -> list[str]:
    return [] if choice == "none" else ["--rig", "--rigger", choice]


def start_model_job(argv: list[str], label: str):
    """Model jobs (add / generate / preview) share one slot so two Blender/ComfyUI runs never overlap."""
    log_dir = models.MODELS / "_logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log = log_dir / f"ui_{label}.log"
    f = open(log, "w", encoding="utf-8")
    f.write("job: run.py " + " ".join(argv) + "\n")      # so a job lost with the page can be recovered
    f.flush()
    cmd = [sys.executable, "-u", str(RUN_PY), *argv]
    # Own process group, outside the page's job object: the 15-min generate keeps going if the page dies.
    base = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    try:
        proc = subprocess.Popen(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT,
                                creationflags=base | getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0))
    except OSError:                                         # job object forbids breakaway
        proc = subprocess.Popen(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, creationflags=base)
    jobs()[MODEL_JOB] = (proc, log, label, time.time())


@st.cache_resource
def viewer_port() -> int:
    """One read-only file server per app process for the 3D inspector (sm/model_server.py)."""
    return model_server.start(st.get_option("server.address") or "")


VIEW_LABELS = {"rigged": ("Rigged", "rigged.blend exported for the browser: skeleton + skin weights"),
               "original": ("Original mesh", "the file as generated / uploaded, before rigging"),
               "model": ("Model", "")}


def inspector(mname: str, e: dict, busy: bool):
    """Interactive 3D view of a library model (three.js page served by sm/model_server.py)."""
    import urllib.parse
    srcs = models.views(mname)
    ready, missing = [], []
    for which, src in srcs.items():
        vf = models.view_file(src)
        label, title = VIEW_LABELS.get(which, (which, ""))
        if vf is None:
            missing.append(label)
        else:
            ready.append({"label": label, "title": title, "url": model_server.url_for(vf),
                          "mb": round(vf.stat().st_size / 1e6, 1)})
    h1, h2 = st.columns([5, 1], vertical_alignment="center")
    h1.subheader(f"🔍 {mname}")
    if h2.button("✖ Close", key="insp_close", width="stretch"):
        st.session_state.inspect = None
        st.rerun()
    if missing:
        c1, c2 = st.columns([4, 1], vertical_alignment="center")
        c1.info(f"{' and '.join(missing)} needs a one-time export before the browser can show it "
                "(Blender, ~20-40 s; Draco-compressed GLB kept next to the model, deleted with it).")
        if c2.button("Prepare 3D view", key="insp_export", disabled=busy, type="primary", width="stretch"):
            start_model_job(["model-view", mname], "3D view")
            st.rerun()
    if not ready:
        return
    concept = next((p for p in (models.MODELS / mname).glob("concept.*") if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
    params = {"name": mname, "height": float(e.get("height", 0) or 0), "turn": float(e.get("turn_fix", 0) or 0),
              "views": ready, "ref": model_server.url_for(concept) if concept else None}
    host = (st.context.headers.get("host") or "localhost").rsplit(":", 1)[0]
    if host in ("localhost", "[::1]"):
        host = "127.0.0.1"
    url = f"http://{host}:{viewer_port()}/viewer#" + urllib.parse.quote(json.dumps(params))
    st.iframe(url, height=760)
    st.caption("Textured / unlit / clay / normals / skin-weight shading, wireframe, open-edge finder, bounding box "
               "with sizes, 2.1 m kit character for scale, measuring tool and bone sliders for rigged models. "
               f"[Open full screen]({url})")


def progress_view(key: str, j, lines: list[str]):
    """Progress bar + time left for a running job (model stages / story render shots)."""
    started = j[3] if len(j) > 3 else time.time()
    elapsed = monitor.fmt_secs(time.time() - started)
    if key == MODEL_JOB:
        seen = st.session_state.setdefault(f"seen_{id(j[0])}", {})
        p = monitor.model_job_progress(lines, seen)
        st.progress(p["fraction"], text=f"⏳ {j[2]}: {p['stage']} · about {monitor.fmt_secs(p['left'])} left "
                                         f"· {elapsed} elapsed")
        icons = {"done": "✅", "running": "🔄", "waiting": "▫️"}
        st.caption("  ".join(f"{icons[state]} {label}" for label, state in p["stages"]))
        if p["stage"].startswith(("3D model", "Concept", "Auto-rig")):
            step = monitor.comfy_step()
            if step:
                st.caption(f"ComfyUI: {step['what']} {step['n']}/{step['of']} (this step: {step['left']} left)")
    elif j[2] in ("preview", "final"):
        story = load_json(STORIES / key / "story.json", {})
        p = monitor.render_progress(lines, len(story.get("shots", [])), started)
        st.progress(p["fraction"], text=f"⏳ {j[2]} render: {p['stage']} · "
                                         f"{monitor.fmt_secs(p['left'])} left · {elapsed} elapsed")
    else:
        st.info(f"⏳ {j[2]} running... ({elapsed})")


def learn_timings(j):
    """After a successful model job, fold the measured stage times into the time-left estimates."""
    seen = st.session_state.pop(f"seen_{id(j[0])}", None)
    if seen and j[0].returncode == 0:
        monitor.learn(monitor.stage_durations(seen, time.time()))


def system_panel():
    """Live load: GPU, PC RAM, ComfyUI in WSL. Local models have no quota; the limits are memory."""
    @st.fragment(run_every=5)
    def _sys():
        g = monitor.gpu()
        if g:
            st.progress(min(g["used"] / g["total"], 1.0),
                        text=f"GPU VRAM {g['used'] / 1024:.1f}/{g['total'] / 1024:.0f} GB · load {g['util']}%")
        r = monitor.host_ram()
        if r:
            st.progress(min(r[0] / r[1], 1.0), text=f"PC RAM {r[0]:.1f}/{r[1]:.0f} GB")
            if r[0] / r[1] > 0.9:
                st.warning("PC memory nearly full: close apps or the page may be stopped.")
        c = monitor.comfy()
        if c["online"]:
            st.progress(min(c["ram_used"] / c["ram_total"], 1.0),
                        text=f"ComfyUI (WSL) RAM {c['ram_used']:.1f}/{c['ram_total']:.0f} GB")
            q = "idle" if not (c["running"] or c["pending"]) else f"{c['running']} running, {c['pending']} queued"
            st.caption(f"ComfyUI: {q}")
        else:
            st.caption("ComfyUI: offline (start it in WSL to generate/rig)")
        st.caption("Local models (FLUX, TRELLIS, MIA, Blender, Whisper) have no quota: the limits are the "
                   "memory bars above. The writer uses your Claude plan via `claude -p`.")
    with st.expander("🖥️ System", expanded=True):
        _sys()


def speed_panel():
    """Close memory-hungry apps (browsers, Discord, overlays) to give ComfyUI more VRAM/RAM: sm/sysfree.py.
    Works during a running job: the next picture/clip loads with the freed memory (the current one keeps its split)."""
    from sm import comfy, sysfree
    with st.expander("⚡ Speed up generation", expanded=False):
        st.caption("Local video/image models are much faster when they fit in GPU memory. Close apps that hold VRAM "
                   "or RAM. You can do it mid-generation: it speeds up every picture/clip from the next one on.")
        if st.button("🔍 Scan memory use", key="speed_scan"):
            st.session_state.speed_rows = sysfree.plan()
        rows = st.session_state.get("speed_rows")
        if rows is None:
            st.caption("Scan to see which apps could be closed.")
        elif not rows:
            st.success("Nothing on the close list is using much memory.")
        else:
            pick = []
            for r in rows:
                label = (f"{r['name']} · VRAM {r['vram'] / 2**30:.1f} GB · RAM {r['ram'] / 2**30:.1f} GB")
                if st.checkbox(label, value=False, key=f"speed_{r['name']}"):
                    pick.append(r["name"])
            st.warning("Closing an app can lose unsaved work in it (browsers reopen their tabs).")
            if st.button(f"Close {len(pick)} app(s)", disabled=not pick, key="speed_close"):
                msgs = []
                sysfree.close_apps(pick, log=msgs.append)
                st.session_state.speed_rows = None
                if comfy.server_status()[0] and not comfy.running_prompts():
                    comfy.fit_reserve(log=msgs.append)          # restart with a smaller reserve while idle
                else:
                    msgs.append("ComfyUI is busy: freed memory is used from its next picture/clip; its reserve is "
                                "re-fitted when you press this again while it's idle.")
                for m in msgs:
                    st.caption(m)
        cfg = sysfree.load_config()
        auto = st.toggle("Ask to close them automatically before talking clips", value=bool(cfg.get("auto")),
                         key="speed_auto", help=f"Shows the list with a {cfg['countdown']} s warning in the job log "
                                                "first. Edit the list in config/free_memory.json.")
        if auto != bool(cfg.get("auto")):
            cfg["auto"] = auto
            sysfree.CONFIG.write_text(json.dumps(cfg, indent=1), encoding="utf-8")


def talk_panel():
    """Where talking clips (InfiniteTalk) are made: this PC's ComfyUI, or a ComfyUI on a rented cloud GPU."""
    from sm import talk
    cfg = talk.load_config()
    with st.expander(f"🎙️ Talking clips: {cfg['mode']}", expanded=False):
        mode = st.radio("Make talking clips", list(talk.MODES), index=list(talk.MODES).index(cfg["mode"]),
                        horizontal=True, key="talk_mode",
                        format_func=lambda m: {"local": "💻 Local (free, slow)", "cloud": "☁️ Cloud GPU (fast)",
                                               "off": "🖼️ Off (animatic: pictures only, minutes)"}[m])
        url = st.text_input("Cloud ComfyUI address", value=cfg.get("cloud_url", ""), key="talk_url",
                            placeholder="https://<your-pod>-8188.proxy.runpod.net",
                            help="A ComfyUI you run on a rented GPU with the InfiniteTalk models (docs/cloud-gpu.md). "
                                 f"If it needs a token, put it in the {cfg['cloud_token_env']} environment variable.")
        if mode != cfg["mode"] or url != cfg.get("cloud_url", ""):
            talk.save_config({**cfg, "mode": mode, "cloud_url": url.strip()})
            st.rerun()
        if mode == "local" and not talk.local_ready():
            st.warning("The local talking-clip models were removed (too slow on this laptop), so 'Local' renders "
                       "pictures. Choose 'Off' and make speaking shots in 🌊 Flow.")
        if mode == "cloud" and st.button("Check cloud", key="talk_check"):
            ok, msg = talk.check_cloud()
            (st.success if ok else st.error)(f"Cloud ComfyUI: {msg}")
        st.caption("Local: ~30 min per 3 s clip on this laptop. Cloud: same workflow and models on a rented GPU, "
                   "minutes per clip. Applies from the next talking clip; stories can override with \"talk_mode\".")


def job_panel(key: str):
    """Live log of a running background job; shows the tail of a failed one."""
    if running(key):
        @st.fragment(run_every=2)
        def _panel():
            j = running(key)
            if not j:
                done = jobs().get(key)
                if done:
                    learn_timings(done)
                st.success("Job finished.")
                if st.button("Refresh page", key=f"refresh_{key}"):
                    st.rerun()
                return
            lines = j[1].read_text(encoding="utf-8", errors="replace").splitlines() if j[1].exists() else []
            progress_view(key, j, lines)
            with st.expander("Log", expanded=False):
                st.code("\n".join(lines[-12:]) or "(starting)")
        _panel()
        return True
    last = jobs().get(key)
    if last and last[0].returncode not in (0, None):
        newer_video = any(p.stat().st_mtime > last[3] for p in videos(key).values()) if len(last) > 3 else False
        if newer_video:                        # fixed since (e.g. rendered again): the old error is history
            jobs().pop(key, None)
            return False
        c1, c2 = st.columns([5, 1], vertical_alignment="center")
        c1.error(f"The last {last[2]} job failed (exit {last[0].returncode}). The end of its log is below; press "
                 f"the step button again to retry.")
        if c2.button("✖ Clear", key=f"clear_job_{key}", help="Hide this old error"):
            jobs().pop(key, None)
            st.rerun()
        with st.expander("Error log", expanded=True):
            st.code("\n".join(last[1].read_text(encoding="utf-8", errors="replace").splitlines()[-20:]))
    return False


def shot_rows(story: dict) -> list[dict]:
    groups = story.get("groups", {})
    rows = []
    for s in story.get("shots", []):
        props = []
        shot_props = s.get("props") or []
        if isinstance(shot_props, dict):          # roblox: {"chest": {"hidden": true}}
            props = [f"{k} ({'hidden' if v.get('hidden') else 'shown'})" for k, v in shot_props.items()]
            shot_props = []
        for p in shot_props:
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
    if st.button(f"🧱 Models ({len(models.load())})", width="stretch"):
        st.session_state.pick = "__models__"
    if st.button("💾 Storage", width="stretch", help="What takes disk space, biggest first"):
        st.session_state.pick = "__storage__"
    system_panel()
    speed_panel()
    talk_panel()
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
    c0, c1, c2, c3 = st.columns(4)
    from sm import languages
    lang = c3.selectbox("Language", list(languages.LANGUAGES), format_func=lambda k: languages.LANGUAGES[k]["name"],
                        help="Spoken lines, title and captions; voices come from that language's countries/accents.")
    engine = c0.selectbox("Engine", list(writer.ENGINES), format_func=str.capitalize,
                          help="Blender: built automatically. Roblox: real avatars; the set is built in Studio first. "
                               "Drama: photoreal AI pictures (ComfyUI must be running). See docs/engines.md.")
    fmt = c1.selectbox("Format", writer.formats_for(engine), format_func=lambda f: f.replace("_", " "))
    secs = c2.selectbox("Length", [None, 20, 30, 45, 60, 90, 120],
                        format_func=lambda v: "Auto (fits the script)" if v is None else f"about {v}s",
                        help="Auto: the writer uses as many shots as the idea needs, with no padding.")
    style = "real"
    if engine == "blender" and fmt == "explainer":
        style = st.radio("Look", list(writer.STYLES), format_func=writer.STYLES.get, horizontal=True,
                         help="Realistic: textured mid-poly scenes, things drop/pop in, no text signs (the default). "
                              "Blocky: the old primitive-shape kit with labels.")
        st.caption("Realistic explainers: check the stills, then render the final directly (~5-6 min for 40 s).")
    else:
        st.caption(writer.FORMATS[fmt] + (f" · {writer.ENGINES[engine]}" if engine != "blender" else ""))
    if st.button("✍️ Write script", type="primary", disabled=not idea.strip()):
        with st.status("Writing script (usually 1-3 minutes; Roblox stories take three passes, so longer)...", expanded=True) as box:
            try:
                d, story, warns = writer.write_story(idea.strip(), fmt, secs, log=box.write, engine=engine,
                                                   language=lang, style=style)
                box.update(label=f"Script ready: {d.name}", state="complete")
                st.session_state.pick = d.name
                st.rerun()
            except Exception as e:
                box.update(label="Script failed", state="error")
                st.error(str(e))
    st.stop()


# ---------- storage ----------
def mb(n: int) -> str:
    return f"{n / 1e9:.2f} GB" if n >= 1e9 else f"{n / 1e6:.0f} MB" if n >= 1e6 else f"{n / 1e3:.0f} KB"


if pick == "__storage__":
    from sm import cleanup
    st.header("💾 Storage")
    use = cleanup.usage()
    tot_s = sum(r["total"] - r["models"] for r in use["stories"])      # story models are counted under Models
    tot_m = sum(r["total"] for r in use["models"])
    tot_l = sum(r["total"] for r in use["leftovers"])
    m = st.columns(4)
    m[0].metric("Stories + videos", mb(tot_s))
    m[1].metric("Models", mb(tot_m))
    m[2].metric("Leftovers", mb(tot_l))
    m[3].metric("Free on disk", mb(use["free"]))
    st.caption("Biggest first. **Trim** deletes only rendered frames + scratch (keeps script, voice, stills and "
               "videos; the next render re-makes them). **Discard** deletes the whole idea and its generated models.")

    biggest = max([r["total"] for r in use["stories"] + use["models"]] or [1]) or 1
    tab_s, tab_m = st.tabs([f"🎬 Stories ({len(use['stories'])})", f"🧱 Models ({len(use['models'])})"])
    with tab_s:
        for r in use["stories"]:
            n = r["name"]
            busy_s = bool(running(n))
            c1, c2, c3 = st.columns([4, 1, 1], vertical_alignment="center")
            with c1:
                st.progress(r["total"] / biggest, text=f"**{n}** · {mb(r['total'])} · "
                                                        f"{BADGE.get(status(n)['status'], '')}")
                st.caption(" · ".join(f"{label} {mb(r[k])}" for k, label in
                                      (("frames", "🎞️ frames"), ("videos", "🎬 videos"),
                                       ("models", "🧱 models"), ("rest", "📄 voice/stills/script")) if r[k]))
            if c2.button("✂️ Trim", key=f"trim_{n}", disabled=busy_s or r["frames"] == 0, width="stretch",
                         help=f"Frees {mb(r['frames'])}"):
                cleanup.trim(n, log=st.toast)
                st.rerun()
            with c3.popover("🗑️ Discard", width="stretch"):
                st.markdown(f"Delete **{n}**, its videos and generated models ({mb(r['total'])})? Can't be undone.")
                if st.checkbox("Yes, throw it away", key=f"sdiscard_{n}"):
                    if st.button("🗑️ Discard for good", type="primary", key=f"sdiscard_btn_{n}"):
                        discard_story(n)
                        st.session_state.pick = "__storage__"
                        st.rerun()
    with tab_m:
        model_busy = bool(running(MODEL_JOB))
        for r in use["models"]:
            n = r["name"]
            c1, c2 = st.columns([5, 1], vertical_alignment="center")
            owner = f"made for story **{r['story']}**" if r["story"] else "your library model"
            with c1:
                st.progress(r["total"] / biggest, text=f"**{n}** · {mb(r['total'])} · {r['kind']} · {owner}")
            with c2.popover("🗑️ Delete", width="stretch"):
                if r["story"]:
                    st.markdown(f"Delete **{n}**? The story {r['story']} would generate it again (~12 min) "
                                "on its next stills/render.")
                else:
                    st.warning(f"**{n}** is one of your own library models. Deleting it is permanent.")
                if st.checkbox("Yes, delete it", key=f"mdel_{n}"):
                    if st.button("🗑️ Delete for good", type="primary", key=f"mdel_btn_{n}", disabled=model_busy):
                        models.delete(n)
                        st.toast(f"deleted {n} ({mb(r['total'])})")
                        st.rerun()
        if use["leftovers"]:
            st.divider()
            st.caption("Leftovers: " + " · ".join(f"{r['name']} {mb(r['total'])}" for r in use["leftovers"])
                       + " (half-finished downloads, preview scratch, logs)")
            if st.button("🧹 Sweep leftovers", disabled=model_busy,
                         help="Removes preview scratch, downloads older than 3 h and models of deleted stories"):
                cleanup.sweep(log=st.toast)
                st.rerun()
    st.stop()


# ---------- model library ----------
if pick == "__models__":
    st.header("🧱 Model library")
    st.caption("Custom models for stories: as props (`{\"type\": \"model\", \"model\": \"name\"}`) or as characters "
               "(`\"characters\": {\"bot\": {\"model\": \"name\"}}`). The script writer sees this list. "
               "Use your own or properly licensed models only.")
    busy = job_panel(MODEL_JOB)
    incoming = models.MODELS / "_incoming"
    tab_lib, tab_gen, tab_up = st.tabs(["📚 Library", "✨ Generate (ComfyUI)", "⬆️ Upload"])

    with tab_gen:
        cfg = comfy.load_config()
        ok, msg = comfy.server_status(cfg)
        (st.success if ok else st.warning)(f"ComfyUI {msg}")
        with st.expander("Connection & workflow", expanded=not ok or not comfy._wf_path(cfg).exists()):
            url = st.text_input("ComfyUI URL", cfg["url"])
            wf_file = st.file_uploader("Your 3D workflow, exported with Workflow ▸ Export (API)", type=["json"])
            out_dir = st.text_input("ComfyUI output folder (optional fallback)", cfg.get("output_dir", ""))
            if st.button("Save connection"):
                cfg.update(url=url.strip(), output_dir=out_dir.strip())
                if wf_file:
                    path = comfy._wf_path(cfg)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(wf_file.getvalue())
                    cfg.pop("prompt_input", None)
                    cfg.pop("image_input", None)
                comfy.save_config(cfg)
                st.rerun()
        try:
            wf = comfy.load_workflow(cfg)
        except Exception as e:
            wf = None
            st.info(str(e))
        if wf:
            cand = comfy.candidates(wf)
            t_in, i_in = comfy.pick_inputs(wf, cfg)
            st.caption(f"Workflow: {len(wf)} nodes · {comfy._wf_path(cfg).name}")
            c1, c2 = st.columns(2)
            t_opts = [None] + [[c["node"], c["field"]] for c in cand["text"]]
            t_lab = {f"{c['node']}.{c['field']}": f"#{c['node']} {c['title']} · \"{c['value'][:30]}\""
                     for c in cand["text"]}
            t_sel = c1.selectbox("Prompt goes into", t_opts, index=t_opts.index(t_in) if t_in in t_opts else 0,
                                 format_func=lambda o: t_lab.get(f"{o[0]}.{o[1]}", str(o)) if o else "(none)")
            i_opts = [None] + [[c["node"], c["field"]] for c in cand["image"]]
            i_sel = c2.selectbox("Reference image goes into", i_opts, index=i_opts.index(i_in) if i_in in i_opts else 0,
                                 format_func=lambda o: f"#{o[0]} LoadImage" if o else "(none)")
            if t_sel != t_in or i_sel != i_in:
                cfg.update(prompt_input=t_sel, image_input=i_sel)
                comfy.save_config(cfg)
            with st.form("gen"):
                g_name = st.text_input("Name", placeholder="e.g. delivery robot")
                g_desc = st.text_area("Describe the character (FLUX makes the concept art, then 3D)",
                                      placeholder="a chubby cartoon gardener with a red cap, bushy beard, yellow shirt "
                                                  "and green overalls",
                                      help="Leave empty when you upload your own reference image below.")
                g_img = st.file_uploader("…or your own reference image (best: front view, full body, plain background)",
                                         type=["png", "jpg", "jpeg", "webp"], disabled=i_sel is None)
                g_prompt = st.text_input("Workflow text prompt (only if your 3D workflow takes text)",
                                         disabled=t_sel is None)
                c1, c2 = st.columns(2)
                g_h = c1.number_input("Height in scenes (m)", 0.1, 100.0, 1.8, 0.1,
                                      help="A blocky person is 2.1 m. The model is scaled to this height.")
                g_kind = c2.selectbox("Kind", ["prop", "character"])
                g_rig = st.selectbox("🦴 Rig it", list(RIG_CHOICES), format_func=RIG_CHOICES.get, index=2,
                                     help="Rigged humanoids follow story poses, walk and wave. MIA suits realistic "
                                          "and stylised humanoids; the Blender rig suits blocky ones.")
                go = st.form_submit_button("✨ Generate", type="primary", disabled=busy or not ok)
            if go:
                if not g_name.strip() or not (g_desc.strip() or g_prompt.strip() or g_img):
                    st.error("Give it a name and a description or image.")
                else:
                    argv = ["model-gen", g_name.strip(), "--height", str(g_h), "--kind", g_kind] + rig_args(g_rig)
                    if g_prompt.strip():
                        argv += ["--prompt", g_prompt.strip()]
                    if g_desc.strip() and not g_img:
                        argv += ["--describe", g_desc.strip()]
                    if g_img:
                        incoming.mkdir(parents=True, exist_ok=True)
                        ip = incoming / f"ref_{int(time.time())}{Path(g_img.name).suffix}"
                        ip.write_bytes(g_img.getvalue())
                        argv += ["--image", str(ip)]
                    start_model_job(argv, "generate")
                    st.rerun()

    with tab_up:
        with st.form("upload"):
            up = st.file_uploader("Model file (.glb works best: one file with textures and animations)",
                                  type=[e.lstrip(".") for e in models.EXTS])
            u_name = st.text_input("Name")
            c1, c2 = st.columns(2)
            u_h = c1.number_input("Height in scenes (m)", 0.1, 100.0, 1.8, 0.1)
            u_kind = c2.selectbox("Kind", ["prop", "character"])
            u_desc = st.text_input("Description (helps the script writer)")
            u_lic = st.text_input("Source / licence", placeholder="made by me / CC0 from ...")
            u_rig = st.selectbox("🦴 Rig it", list(RIG_CHOICES), format_func=RIG_CHOICES.get,
                                 help="For models without their own skeleton/animations.")
            add_it = st.form_submit_button("Add to library", type="primary", disabled=busy)
        if add_it:
            if not up or not u_name.strip():
                st.error("Choose a file and give it a name.")
            else:
                incoming.mkdir(parents=True, exist_ok=True)
                fp = incoming / up.name
                fp.write_bytes(up.getvalue())
                start_model_job(["model-add", u_name.strip(), "--file", str(fp), "--height", str(u_h),
                                 "--kind", u_kind, "--desc", u_desc, "--license", u_lic] + rig_args(u_rig),
                                "upload")
                st.rerun()

    with tab_lib:
        cat = models.load()
        if not cat:
            st.info("No models yet. Generate one with ComfyUI or upload a file.")
        insp = st.session_state.get("inspect")
        if insp in cat:
            with st.container(border=True):
                inspector(insp, cat[insp], busy)
        cols = st.columns(3)
        for k, (mname, e) in enumerate(sorted(cat.items())):
            with cols[k % 3], st.container(border=True):
                pv = models.PREVIEWS / f"{mname}.jpg"
                if pv.exists():
                    st.image(str(pv), width="stretch")
                st.markdown(f"**{mname}** · {e.get('kind', 'prop')} · {e.get('height', 1.8):g} m")
                if st.button("🔍 Inspect in 3D", key=f"i_{mname}", width="stretch",
                             type="primary" if insp == mname else "secondary"):
                    st.session_state.inspect = mname
                    st.rerun()
                st.caption(" · ".join(x for x in [e.get("description", ""), f"🦴 rigged ({e.get('rigger', 'blender')}): poses, walk, wave"
                                                  if e.get("rig") == "humanoid" else f"🦴 rigged ({e.get('rigger')}), "
                                                  "custom skeleton" if e.get("rig") == "custom" else f"clips: {', '.join(e['anims'])}"
                                                  if e.get("anims") else "no animation",
                                                  f"from {e.get('source', '?')}"] if x))
                with st.expander("Edit"):
                    h = st.number_input("Height (m)", 0.1, 100.0, float(e.get("height", 1.8)), 0.1, key=f"h_{mname}")
                    tf = st.select_slider("Turn so the front faces camera", [0, 90, 180, 270],
                                          int(e.get("turn_fix", 0)) % 360, key=f"tf_{mname}")
                    kd = st.selectbox("Kind", ["prop", "character"], ["prop", "character"].index(e.get("kind", "prop")),
                                      key=f"k_{mname}")
                    ds = st.text_input("Description", e.get("description", ""), key=f"d_{mname}")
                    if st.button("Save + re-render preview", key=f"s_{mname}", disabled=busy):
                        models.update(mname, height=h, turn_fix=float(tf), kind=kd, description=ds)
                        start_model_job(["model-preview", mname], "preview")
                        st.rerun()
                    rigged = e.get("rig") in ("humanoid", "custom")
                    rg = st.selectbox("Rigger", list(models.RIGGERS), format_func=models.RIGGERS.get,
                                      index=list(models.RIGGERS).index(e.get("rigger", "mia")), key=f"rg_{mname}")
                    r1, r2 = st.columns(2)
                    if r1.button("🦴 Re-rig" if rigged else "🦴 Rig", key=f"r_{mname}", disabled=busy,
                                 help="Cleans the mesh (welds it, removes a ground slab and floating bits), then builds a "
                                      "skeleton so story poses, walk and wave move this character."):
                        start_model_job(["model-rig", mname, "--rigger", rg], "rig")
                        st.rerun()
                    if rigged and r2.button("Remove rig", key=f"ur_{mname}", disabled=busy):
                        models.unrig(mname)
                        start_model_job(["model-preview", mname], "preview")
                        st.rerun()
                    if st.checkbox("I want to delete this model", key=f"del_{mname}"):
                        if st.button("🗑️ Delete", key=f"x_{mname}", disabled=busy):
                            models.delete(mname)
                            st.rerun()
    st.stop()


# ---------- story page ----------
name = pick
sdir = STORIES / name
story_path = sdir / "story.json"
story = load_json(story_path, {})
stat = status(name)
errors, warns = validate.check(story) if story else (["story.json is missing or not valid JSON"], [])

job = running(name)
h1, h2 = st.columns([5, 1], vertical_alignment="bottom")
h1.header(story.get("title", name))
with h2.popover("🗑️ Discard", width="stretch"):
    n_models = sum(1 for e in models.load().values() if e.get("story") == name and e.get("temp"))
    st.markdown(f"Throw **{name}** away? Deletes the story folder, its videos in output/"
                + (f" and the **{n_models} model(s)** generated for it" if n_models else "")
                + ". Can't be undone.")
    if job:
        st.warning(f"This also stops the running {job[2]} job (and its ComfyUI generation).")
    if st.checkbox("Yes, throw this idea away", key=f"discard_{name}"):
        if st.button("🗑️ Discard for good", type="primary", key=f"discard_btn_{name}"):
            discard_story(name)
            st.rerun()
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


def episode_steps():
    """Where this episode stands and the one thing to do next, with its button (so nobody has to hunt the tabs)."""
    shots = story.get("shots", [])
    drama = story.get("engine") == "drama"
    stills = [s for s in shots if (sdir / "build" / "stills" / f"{s.get('id')}.jpg").exists()]
    vids = videos(name)
    newest_vid = max((p.stat().st_mtime for p in vids.values()), default=0)
    inputs = [story_path, *(sdir / "build" / "flow").glob("*.mp4"), *(sdir / "build" / "images").glob("*.png")]
    video_fresh = bool(vids) and newest_vid >= max((p.stat().st_mtime for p in inputs if p.exists()), default=0)
    heroes = [s for s in shots if s.get("flow")]
    flow_done = sum(1 for s in shots if (sdir / "build" / "flow" / f"{s.get('id')}.mp4").exists())
    per_pic = "~2 min" if drama else "~1 s" if story.get("engine", "blender") == "blender" else "~10 s"
    steps = [("📜 Script", not errors, "Read the script and shot list in **📜 Script & shots**. Edit story.json there "
                                       "if something should change, then make the pictures.", None),
             ("🖼️ Pictures", len(stills) == len(shots) and bool(shots),
              f"Make one picture per shot ({len(stills)}/{len(shots)} done, {per_pic} each). Check them in **🖼️ "
              f"Stills**; to redo one, give that shot a new \"seed\" in story.json and make pictures again.",
              ("Make pictures", ["stills"], "stills"))]
    need, got, skip = [], [], False
    if drama:
        # Nothing moves or talks unless a clip was made in Google Flow: that is THE step for dramas, not an extra.
        from sm import drama_render as dr
        need = [s for s in shots if dr.is_talking(s) or s.get("flow")]
        got = [s for s in need if (sdir / "build" / "flow" / f"{s['id']}.mp4").exists()]
        skip = (sdir / "build" / "flow" / ".skip").exists()
        steps.append(("🌊 Flow clips", not need or len(got) == len(need) or skip,
                      f"**This is where the talking and acting come from.** {len(need)} shot(s) need a short clip that "
                      f"you make by hand in Google Flow (everyone who speaks on screen, plus the ⭐ shots); "
                      f"**{len(got)} of {len(need)} done**. Open the **🌊 Flow** tab and follow its numbered steps, one "
                      f"shot at a time (~2-4 min each in your browser). Any shot without a Flow clip stays a still "
                      f"picture with the voice playing over it.", None))
    pictures_only = drama and len(got) < len(need)
    steps += [("🎬 Video", video_fresh and (not pictures_only or skip),     # a pictures-only render isn't "done"
               "Render the episode (voices, cuts, subtitles, music): a few minutes, then it plays in **🎬 Video**."
               + (" Out of date: something changed since the last render." if vids and not video_fresh else "")
               + (f" ⚠️ Only {len(got)} of {len(need)} Flow clips are in, so the other shots will be **still pictures, "
                  f"nobody talks in them**." if pictures_only else ""),
               ("Render video" if not pictures_only else "Render anyway (pictures only)", ["make"], "preview")),
              ("✅ Approve", stat["status"] == "approved", "Watch it in **🎬 Video**, then approve it or note what to "
                                                         "change in **✅ Approve**.", None)]
    nxt = next((i for i, s in enumerate(steps) if not s[1]), None)
    cols = st.columns(len(steps))
    for i, (label, done, _, _) in enumerate(steps):
        cols[i].markdown(f"{'✅' if done else '👉' if i == nxt else '⬜'} **{label}**")
    if nxt is None:
        st.success("This episode is done and approved.")
        return
    label, _, hint, action = steps[nxt]
    box = st.container(border=True)
    box.markdown(f"**Next: {label}**  \n{hint}")
    if label == "🌊 Flow clips":
        b1, b2 = box.columns(2)
        b1.info("👉 Click the **🌊 Flow** tab below to start.")
        if b2.button("Skip Flow: make a pictures-only preview", key="flow_skip",
                     help="Renders without talking clips, e.g. to check the cut and pacing first"):
            (sdir / "build" / "flow").mkdir(parents=True, exist_ok=True)
            (sdir / "build" / "flow" / ".skip").write_text("pictures-only preview chosen in the app", encoding="utf-8")
            st.rerun()
    if action and box.button(f"▶ {action[0]}", type="primary", disabled=bool(job or errors), key=f"step_{nxt}"):
        start_job(name, action[1], action[2])
        st.rerun()


episode_steps()
job_panel(name)

tab_names = ["📜 Script & shots", "🖼️ Stills", "🎬 Video", "📣 Post", "✅ Approve"]
is_drama = story.get("engine") == "drama"
if is_drama:
    tab_names.insert(2, "🌊 Flow")
tabs = st.tabs(tab_names)
tab_script, tab_stills, tab_video, tab_post, tab_approve = tabs[0], tabs[1], tabs[-3], tabs[-2], tabs[-1]

if is_drama:
    with tabs[2]:
        from sm import flow
        from sm import drama_render as dr
        have = flow.status(sdir)
        needed = {s["id"] for s in story.get("shots", []) if dr.is_talking(s) or s.get("flow")}
        done_n = sum(1 for i in needed if have.get(i))
        st.markdown(
            "### Make the talking shots in Google Flow\n"
            "Flow (Google's video tool) is what makes people **move and speak**. It runs in your browser with your "
            "Google account; the app can't do this part for you. For each shot below that says **Needs a Flow clip**:\n"
            "1. Click **⬇️ Picture for Flow** to save the shot's picture.\n"
            "2. Open [Google Flow](https://labs.google/fx/tools/flow) in a new tab and start a project.\n"
            "3. Choose **Frames to Video**, upload the picture as the first frame, and set the shape to **portrait (9:16)**.\n"
            "4. Copy the prompt from the grey box (copy icon at its top right), paste it into Flow and generate.\n"
            "5. Download the clip you like (MP4) and drop it into this shot's upload box here.\n\n"
            "When all needed clips are in, go back to the top and press **▶ Render video**. Dialogue in a Flow clip "
            "uses Flow's voice (the lips match it); subtitles follow it automatically.")
        flow_cast = flow.flow_characters(story)
        if flow_cast:
            with st.expander("**Step 1: create the characters in Flow** (once per story, before the clips)",
                             expanded=done_n == 0):
                st.markdown(
                    "A Flow character keeps the **same face (and voice) in every clip**. For each person below:\n"
                    "1. Download their reference pictures (only they are in these shots; the first is the best match).\n"
                    "2. In Flow, create a new character from those pictures and give it **exactly the name shown**.\n"
                    "3. Paste the description from the first grey box where Flow asks for one.\n"
                    "4. Paste **How they act** into Flow's optional character info panel, so every clip gets the "
                    "same performance and tone of voice.\n\n"
                    "Then, for every shot below, add that person's character to the clip together with the shot's "
                    "picture.")
                chars = story.get("characters") or {}
                for who in flow_cast:
                    refs = flow.character_refs(story, sdir, who)
                    with st.container(border=True):
                        st.markdown(f"**{chars[who].get('name') or who}**")
                        if refs:
                            cols = st.columns(len(refs))
                            for col, p in zip(cols, refs):
                                col.image(str(p), width="stretch")
                                col.download_button("⬇️ Reference", p.read_bytes(),
                                                    file_name=f"{name}_{who}_{p.stem}{p.suffix}",
                                                    key=f"flow_ref_{who}_{p.stem}")
                        else:
                            st.caption("No shot shows only this person yet: render stills first, or use a "
                                       "frame from one of their clips.")
                        st.code(flow.character_prompt(story, who), language=None, wrap_lines=True)
                        acting = flow.character_acting(story, who)
                        if acting:
                            st.markdown("**How they act** (Flow's optional character info panel):")
                            st.code(acting, language=None, wrap_lines=True)
                        else:
                            st.caption("No acting notes for this character (`acting` in story.json); the info "
                                       "panel can stay empty.")
        st.progress(done_n / len(needed) if needed else 1.0,
                    text=f"{done_n} of {len(needed)} needed Flow clips imported")
        order = sorted(story.get("shots", []),
                       key=lambda x: (x["id"] not in needed, bool(have.get(x["id"]))))   # still-needed first
        first_todo = next((s["id"] for s in order if s["id"] in needed and not have.get(s["id"])), None)
        for s in order:
            sid = s["id"]
            with st.container(border=True):
                c1, c2 = st.columns([1, 3])
                pic = flow.start_picture(sdir, sid)
                if have.get(sid):
                    st.markdown("✅ **Flow clip imported**")
                    if st.session_state.get(f"flow_msg_{sid}"):
                        st.caption(st.session_state[f"flow_msg_{sid}"])
                elif sid in needed:
                    st.markdown(("👉 **Make this one next** · " if sid == first_todo else "")
                                + "🎙️ **Needs a Flow clip**" + (" (⭐ hero shot)" if s.get("flow") else
                                                               " (someone speaks on screen)"))
                else:
                    st.markdown("Optional: stays a picture with a camera move unless you make a clip")
                clip = flow.clip_for(sdir, sid)
                with c1:
                    if clip:
                        st.video(str(clip))
                    elif pic:
                        st.image(str(pic), width="stretch")
                    else:
                        st.caption("(render stills first)")
                with c2:
                    who = (story.get("characters") or {}).get(s.get("speaker") or "", {}).get("name")
                    st.markdown(f"**{sid}** · {(who + ': ') if who else ''}{s.get('line', '')}")
                    st.code(flow.veo_prompt(story, s), language=None, wrap_lines=True)
                    b1, b2 = st.columns(2)
                    if pic:
                        b1.download_button("⬇️ Picture for Flow", pic.read_bytes(), file_name=f"{name}_{sid}{pic.suffix}",
                                           key=f"flow_pic_{sid}")
                    if clip and b2.button("Remove Flow clip", key=f"flow_rm_{sid}"):
                        flow.remove_clip(sdir, sid)
                        st.rerun()
                    up = st.file_uploader("Flow clip (.mp4)", type=["mp4", "mov", "webm"], key=f"flow_up_{sid}",
                                          label_visibility="collapsed")
                    if up is not None and st.session_state.get(f"flow_done_{sid}") != up.file_id:
                        try:
                            with st.spinner("Importing: finding the scripted line in the clip..."):
                                dest = flow.import_clip(sdir, sid, up.getvalue())
                            cut = flow.last_import.get(str(dest))
                            st.session_state[f"flow_msg_{sid}"] = (
                                f"✂️ Kept {cut[0]:.1f}–{cut[1]:.1f} s of the download: only the scripted line "
                                f"(Flow often adds a slow start or an extra reply). Listen to check; the full "
                                f"download is kept as build/flow/{sid}.raw.mp4." if cut else
                                "Kept the whole clip (nothing extra was said).")
                            st.session_state[f"flow_done_{sid}"] = up.file_id
                            st.rerun()
                        except ValueError as e:
                            st.error(str(e))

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
    if c1.button("Render stills", disabled=bool(job or errors), help="One image per shot: ~1 s each in Blender, longer in Roblox Studio, "
                                                                        "and AI pictures for drama (cached)"):
        start_job(name, ["stills"], "stills")
        st.rerun()
    if c2.button("👍 Stills look good", disabled=stat["status"] in ("stills_ok", "approved")):
        set_status(name, "stills_ok")
        st.rerun()
    still_dir = sdir / "build" / "stills"
    from sm import story_models
    todo = story_models.missing(sdir)
    if todo:
        st.info(f"Render stills first generates this story's {len(todo)} model(s) with ComfyUI "
                f"({', '.join(todo)}, ~{story_models.MIN_PER_MODEL * len(todo)} min). They're deleted on approval.")
    clips = load_json(still_dir / "clipping.json", {})
    for sid, hits in clips.items():
        for h in hits[:3]:
            st.warning(f"Clipping in **{sid}**: {h['a']} cuts into {h['b']}")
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
    real = story.get("style") in ("real", "toon")
    if real:   # measured 2026-12-11: the 540p preview took ~70% as long as the full 1080p render
        st.info("Realistic explainer: skip the preview. Check every still (Shots tab), then render the final "
                "directly; a 540p preview costs almost as much time as the full 1080p video.")
    if c1.button("Render preview", disabled=bool(job or errors), type="secondary",
                 help="Half resolution" + (": almost as slow as final for realistic explainers" if real
                                           else ", a few minutes")):
        start_job(name, ["make"], "preview")
        st.rerun()
    if c2.button("Render final", disabled=bool(job or errors), type="primary" if real else "secondary",
                 help="Full 1080x1920" + (", ~5-6 min for 40 s (look.speed 'high': ~30 min)" if real else ", much slower")):
        start_job(name, ["make", "--final"], "final")
        st.rerun()
    vids = videos(name)
    if not vids:
        st.caption("No video yet. Check the stills first, then render "
                   + ("the final." if real else "a preview."))
    vcols = st.columns(3)
    for k, (q, path) in enumerate(vids.items()):
        with vcols[k]:
            st.markdown(f"**{q}** · {time.strftime('%Y-%m-%d %H:%M', time.localtime(path.stat().st_mtime))}")
            st.video(str(path))

with tab_post:
    from sm import post as post_text
    pdata = post_text.load(sdir)
    c1, _ = st.columns([1, 3])
    if c1.button("✍️ Rewrite post text" if pdata else "✍️ Write post text", disabled=bool(job),
                 help="Claude writes a title, description and hashtags from the story (no spoilers, story's language). "
                      "A video render writes it automatically the first time."):
        start_job(name, ["post"], "post")
        st.rerun()
    if not pdata:
        st.info("No post text yet. It's written automatically after the first video render, or press the button.")
    else:
        st.caption(f"Written {pdata.get('written', '')}" + (" · edited by you" if pdata.get("edited") else "")
                   + ". Copy each block with the button in its corner. Nothing is posted from here.")
        flags = post_text.audience_flags(pdata)
        if flags:
            st.error("**This text reads as aimed at kids**, but these videos go up as *not made for kids*: "
                     + ", ".join(flags) + ". Edit it below (or rewrite) before posting.")
        st.info("**YouTube audience: choose “No, it's not made for kids.”** These stories are made for a general/teen "
                "audience (suspense, drama, comments drive the channel). Marking them “made for kids” turns off "
                "comments, the bell, cards/end screens and personalized ads. Keep it honest: no titles, hashtags or "
                "topics aimed at children; if a video really is for young kids, mark it “made for kids” instead. "
                "If YouTube changes a video's audience setting, check it in YouTube Studio rather than ignoring it.",
                icon="🧒")
        posts = pdata.get("posts", {})
        yt, tt, ig = st.tabs(["▶️ YouTube Shorts", "🎵 TikTok", "📸 Instagram Reels"])
        with yt:
            st.markdown("**Title**")
            st.code(posts.get("youtube", {}).get("title", ""), language=None, wrap_lines=True)
            st.markdown("**Description**")
            st.code(posts.get("youtube", {}).get("description", ""), language=None, wrap_lines=True)
        with tt:
            st.markdown("**Caption**")
            st.code(posts.get("tiktok", {}).get("description", ""), language=None, wrap_lines=True)
        with ig:
            st.markdown("**Caption**")
            st.code(posts.get("instagram", {}).get("description", ""), language=None, wrap_lines=True)
        with st.expander("✏️ Edit title, description or hashtags"):
            with st.form(f"post_edit_{name}"):
                e_title = st.text_input("Title (max ~70 characters shows fully)", pdata.get("title", ""))
                e_cap = st.text_area("Description (no hashtags here)", pdata.get("post_caption", ""), height=90)
                e_tags = st.text_input("Hashtags (space separated)", " ".join(pdata.get("hashtags", [])),
                                       help=f"{' '.join(post_text.base_tags(story))} are always kept; #Shorts is "
                                            f"added to the YouTube description.")
                if st.form_submit_button("Save"):
                    post_text.save(sdir, e_title, e_cap, e_tags.split(), edited=True)
                    st.rerun()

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
        from sm import story_models as _sm
        keep_pick = {}
        candidates = _sm.keepable(STORIES / name) if (STORIES / name / "story.json").exists() else {}
        if candidates:
            st.markdown("**Models built for this story.** Tick the ones worth reusing in later explainers: only "
                        "their build script is kept (a few KB) in `assets/explainer_props/`. Unticked ones are "
                        "deleted when you approve.")
            for local, spec in candidates.items():
                keep_pick[local] = st.checkbox(f"Keep **{local}** in library — {spec.get('describe', spec['build'])}",
                                               value=bool(spec.get("generic")), key=f"keep_{name}_{local}")
        lib = _sm.library()
        st.caption(f"Explainer prop library: {len(lib) - 1} props, {lib['_bytes'] / 1024:.0f} KB on disk.")
        c1, c2 = st.columns(2)
        if c1.button("✅ Approve", type="primary", disabled=bool(job)):
            set_status(name, "approved", video=str(vids[q].relative_to(ROOT)), quality=q, note=note)
            from sm import cleanup, story_models
            for local, yes in keep_pick.items():
                if yes:
                    try:
                        story_models.keep(STORIES / name, local, log=st.toast)
                    except FileExistsError as e:
                        st.warning(str(e))
            story_models.dispose(name, log=st.toast)       # the story's generated models were only for this video
            cleanup.trim(name, log=st.toast)               # rendered frames + scratch; the video stays in output/
            cleanup.sweep(log=lambda m: None)
            st.rerun()
        if c2.button("↩️ Needs changes", disabled=bool(job)):
            set_status(name, "changes_requested", note=note)
            st.rerun()
        st.caption("Approving records your decision and deletes the models generated for this story. Nothing is "
                   "uploaded; hand-off to clip-machine's queue comes later. Title, description and hashtags for "
                   "posting are in the 📣 Post tab.")
    st.caption("Don't like it? Use 🗑️ Discard at the top of the page.")
    if stat.get("history"):
        with st.expander("History"):
            st.table([{k: h.get(k, "") for k in ("at", "status", "quality", "note")} for h in stat["history"]][::-1])
