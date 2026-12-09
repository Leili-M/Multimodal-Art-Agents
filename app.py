"""Streamlit app: type any subject and watch the Painter and the Critic work, live.

This is an EXTRA on top of the assignment (the assignment run is `python main.py`).
It uses the free-subject mode in freestyle.py; results go to studio_output/, never to output/.

Run:  streamlit run app.py

Flow: landing (hero + "Try it") -> form (subject, examples, max rounds) -> running (the query
bar moves up, the live canvas and the Critic's feedback appear below) -> done (results).
"""
import asyncio
import io
import os
import re
import threading
import zipfile
from pathlib import Path

import pandas as pd
import streamlit as st

import config
from freestyle import run_freestyle

ASSETS = Path(__file__).parent / "assets"
EXAMPLES = [
    ("🗼 Lighthouse", "a lighthouse on a rocky island at night, with a beam of light over the sea"),
    ("🎈 Balloon", "a red hot-air balloon over green hills on a sunny day, with two small clouds"),
    ("🏡 Cabin", "a cozy wooden cabin in a snowy pine forest at dusk, smoke rising from the chimney"),
    ("⛵ Sailboat", "a sailboat on calm turquoise water at sunset, with an orange sun touching the horizon"),
    ("🐱 Cat", "a cartoon cat sitting on a fence under a full moon"),
]

st.set_page_config(page_title="Art Agents", page_icon="🎨", layout="wide",
                   initial_sidebar_state="collapsed")
ss = st.session_state
ss.setdefault("stage", "landing")
ss.setdefault("subject_input", "")
ss.setdefault("max_rounds", 12)

# ---------------------------------------------------------------- style
RED = "#C1121B"       # a little darker than a bright web red
RED_DARK = "#8E0C13"
CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=EB+Garamond:ital,wght@0,400;0,500;0,600;0,700;1,400&display=swap');
:root {{ --red:{RED}; --red-dark:{RED_DARK}; --ink:#2a1d1d; }}
.stApp, .stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
.stApp button, .stApp input, .stApp textarea, .stMarkdown, .stCaption {{
  font-family:'EB Garamond', Garamond, 'Times New Roman', serif !important; }}
.stApp {{ background:#fbf7f4; }}
#MainMenu, footer, header[data-testid="stHeader"] {{ visibility:hidden; height:0; }}
.block-container {{ padding-top:1.2rem !important; max-width:1180px; }}

/* animations */
@keyframes fadeUp   {{ from {{opacity:0; transform:translateY(46px)}} to {{opacity:1; transform:none}} }}
@keyframes fadeIn   {{ from {{opacity:0}} to {{opacity:1}} }}
@keyframes riseUp   {{ from {{opacity:.2; transform:translateY(220px) scale(1.04)}} to {{opacity:1; transform:none}} }}
@keyframes popIn    {{ 0% {{opacity:0; transform:translateY(30px) scale(.97)}} 100% {{opacity:1; transform:none}} }}
@keyframes heroIn   {{ from {{opacity:0; transform:translateY(-18px)}} to {{opacity:1; transform:none}} }}

/* top bar */
.aa-top {{ display:flex; align-items:center; justify-content:space-between; background:var(--red);
  color:#fff; padding:12px 26px; border-radius:16px; margin-bottom:22px;
  box-shadow:0 8px 22px rgba(142,12,19,.22); animation:heroIn .5s ease both; }}
.aa-logo {{ display:flex; align-items:center; gap:12px; font-size:1.55rem; font-weight:700; letter-spacing:.3px; }}
.aa-logo span.dot {{ width:40px; height:40px; border-radius:50%; background:#fff; display:grid;
  place-items:center; font-size:1.3rem; }}
.aa-badge {{ font-size:1.02rem; background:rgba(255,255,255,.16); padding:6px 14px; border-radius:999px; }}

/* cards built from st.columns rows, found through hidden marker elements */
.mk {{ display:none; }}
div[data-testid="stHorizontalBlock"]:has(.mk-hero) {{
  background:linear-gradient(135deg, var(--red) 0%, #A70F17 55%, var(--red-dark) 100%);
  border-radius:24px; padding:44px 54px 30px 54px; color:#fff;
  box-shadow:0 22px 48px rgba(142,12,19,.30); animation:heroIn .7s ease both; }}
div[data-testid="stHorizontalBlock"]:has(.mk-hero) h1 {{ color:#fff; font-size:3.1rem; line-height:1.08;
  font-weight:600; margin:0 0 .6rem 0; }}
div[data-testid="stHorizontalBlock"]:has(.mk-hero) p {{ color:#fff; font-size:1.28rem; line-height:1.5; opacity:.95; }}
div[data-testid="stHorizontalBlock"]:has(.mk-hero) button {{ background:#fff !important; color:var(--red) !important;
  border:none !important; border-radius:12px !important; padding:.6rem 2.2rem !important;
  font-size:1.35rem !important; font-weight:700 !important; box-shadow:0 10px 24px rgba(0,0,0,.22);
  transition:transform .2s ease, box-shadow .2s ease; }}
div[data-testid="stHorizontalBlock"]:has(.mk-hero) button:hover {{ transform:translateY(-2px) scale(1.03);
  box-shadow:0 14px 30px rgba(0,0,0,.28); }}
div[data-testid="stHorizontalBlock"]:has(.mk-hero) button p {{ color:var(--red) !important; font-size:1.35rem !important; }}

.aa-banner {{ display:flex; align-items:center; gap:22px; background:linear-gradient(135deg,var(--red),var(--red-dark));
  color:#fff; border-radius:22px; padding:10px 34px; box-shadow:0 16px 36px rgba(142,12,19,.25);
  animation:fadeIn .5s ease both; }}
.aa-banner svg {{ width:130px; height:130px; flex:none; }}
.aa-banner h2 {{ color:#fff; margin:0; font-size:2.1rem; font-weight:600; }}
.aa-banner p {{ margin:.2rem 0 0 0; font-size:1.15rem; opacity:.92; }}

div[data-testid="stHorizontalBlock"]:has(.mk-steps) > div {{ background:#fff; border-radius:18px; padding:18px 22px;
  box-shadow:0 8px 22px rgba(60,20,20,.07); animation:fadeUp .8s ease both; }}
div[data-testid="stHorizontalBlock"]:has(.mk-steps) h3 {{ color:var(--red); margin:0; font-size:1.45rem; }}
div[data-testid="stHorizontalBlock"]:has(.mk-steps) p {{ font-size:1.12rem; color:#4b3a3a; margin:.3rem 0 0 0; }}

div[data-testid="stHorizontalBlock"]:has(.mk-form) {{ background:#fff; border-radius:24px; padding:30px 36px 18px 36px;
  margin-top:22px; box-shadow:0 18px 44px rgba(60,20,20,.10); animation:fadeUp .7s cubic-bezier(.2,.8,.2,1) both; }}
div[data-testid="stHorizontalBlock"]:has(.mk-form) input {{ border-radius:999px !important; padding:.85rem 1.4rem !important;
  font-size:1.3rem !important; border:2px solid #eadcdc !important; background:#fff !important; }}
div[data-testid="stHorizontalBlock"]:has(.mk-form) input:focus {{ border-color:var(--red) !important; }}
div[data-testid="stHorizontalBlock"]:has(.mk-form) div[data-baseweb="input"] {{ border:none !important; background:transparent !important; }}

div[data-testid="stHorizontalBlock"]:has(.mk-chips):not(:has(.mk-form)) button {{ border-radius:999px !important; border:1.5px solid #ecd2d2 !important;
  background:#fff5f5 !important; color:var(--ink) !important; font-size:1.05rem !important; }}
div[data-testid="stHorizontalBlock"]:has(.mk-chips):not(:has(.mk-form)) button:hover {{ border-color:var(--red) !important; color:var(--red) !important; }}

div[data-testid="stHorizontalBlock"]:has(.mk-start):not(:has(.mk-form)):not(:has(.mk-result)) button {{ background:var(--red) !important; color:#fff !important;
  border:none !important; border-radius:999px !important; font-size:1.3rem !important; font-weight:700 !important;
  padding:.55rem 1.4rem !important; box-shadow:0 10px 22px rgba(142,12,19,.28); }}
div[data-testid="stHorizontalBlock"]:has(.mk-start):not(:has(.mk-form)):not(:has(.mk-result)) button p {{ color:#fff !important; font-size:1.3rem !important; }}
div[data-baseweb="slider"] div[role="slider"] {{ background:var(--red) !important; border-color:var(--red) !important; }}

.aa-query {{ display:flex; align-items:center; gap:14px; background:#fff; border:2px solid #eadcdc; border-radius:999px;
  padding:12px 24px; font-size:1.35rem; box-shadow:0 12px 30px rgba(60,20,20,.10); }}
.aa-query.animate {{ animation:riseUp .9s cubic-bezier(.2,.8,.2,1) both; }}
.aa-query .q {{ flex:1; color:var(--ink); }}
.aa-query .pill {{ background:var(--red); color:#fff; padding:4px 14px; border-radius:999px; font-size:1.05rem; }}
.aa-query .pill.done {{ background:#2f8f5b; }}

div[data-testid="stHorizontalBlock"]:has(.mk-stage) > div {{ background:#fff; border-radius:22px; padding:22px 26px;
  box-shadow:0 14px 36px rgba(60,20,20,.09); animation:popIn .8s .35s cubic-bezier(.2,.8,.2,1) both; }}
div[data-testid="stHorizontalBlock"]:has(.mk-stage) {{ margin-top:22px; }}
div[data-testid="stHorizontalBlock"]:has(.mk-stage) h3 {{ color:var(--red); font-size:1.5rem; margin:0 0 .4rem 0; }}
div[data-testid="stHorizontalBlock"]:has(.mk-stage) img {{ border-radius:14px; box-shadow:0 8px 20px rgba(0,0,0,.18); }}

div[data-testid="stHorizontalBlock"]:has(.mk-result) {{ background:#fff; border-radius:22px; padding:24px 30px; margin-top:22px;
  box-shadow:0 14px 36px rgba(60,20,20,.09); animation:fadeUp .7s ease both; }}
div[data-testid="stHorizontalBlock"]:has(.mk-result) h3 {{ color:var(--red); font-size:1.5rem; }}
div[data-testid="stHorizontalBlock"]:has(.mk-result) img {{ border-radius:14px; }}
div[data-testid="stDownloadButton"] button {{ border-radius:999px !important; border:1.5px solid var(--red) !important; color:var(--red) !important; }}
div[data-testid="stDownloadButton"] button p {{ color:var(--red) !important; }}
div[data-testid="stExpander"] {{ background:#fff; border-radius:16px; }}
.aa-section {{ color:var(--red); font-size:1.7rem; font-weight:600; margin:28px 0 6px 0; }}
</style>
"""


def painter_svg() -> str:
    """The animated cartoon painter, as one line of inline SVG (markdown-safe)."""
    svg = (ASSETS / "painter.svg").read_text(encoding="utf-8")
    svg = re.sub(r"<!--.*?-->", "", svg, flags=re.S)
    return " ".join(line.strip() for line in svg.splitlines() if line.strip())


def html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def marker(name: str) -> None:
    html(f'<div class="mk mk-{name}"></div>')


def top_bar() -> None:
    html(f'<div class="aa-top"><div class="aa-logo"><span class="dot">🎨</span>Art Agents</div>'
         f'<div class="aa-badge">Google ADK · Gemma 4 31B · {config.PROVIDER}</div></div>')


def query_bar(subject: str, state: str, animate: bool) -> None:
    pill = '<span class="pill done">finished</span>' if state == "done" else '<span class="pill">painting…</span>'
    safe = subject.replace("<", "&lt;").replace(">", "&gt;")
    html(f'<div class="aa-query{" animate" if animate else ""}"><span>🔎</span>'
         f'<span class="q">{safe}</span>{pill}</div>')


def zip_folder(folder: Path) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(folder.iterdir()):
            if file.is_file():
                archive.write(file, arcname=file.name)
    return buffer.getvalue()


def score_chart(rounds: list[dict], target) -> None:
    scores = [(r["round"], r["score"]) for r in rounds if r.get("score") is not None]
    if scores:
        frame = pd.DataFrame(scores, columns=["round", "score"]).set_index("round")
        target.line_chart(frame, y="score", height=200, color=RED)


def show_history(rounds: list[dict]) -> None:
    html('<div class="aa-section">Round by round</div>')
    for item in reversed(rounds):
        score = f"{item['score']:g}/10" if item.get("score") is not None else "…"
        kept = {True: "  ·  ✅ kept", False: "  ·  ↩ discarded"}.get(item.get("kept"), "")
        with st.expander(f"Round {item['round']}  ·  Critic score {score}{kept}", expanded=item is rounds[-1]):
            left, right = st.columns([1, 2])
            if item.get("png"):
                left.image(item["png"], width=260)
            if item.get("summary"):
                right.markdown(f"**🎨 Painter:** {item['summary']}")
            if item.get("critique"):
                right.markdown("**🧐 Critic:**")
                right.markdown(item["critique"])


# ---------------------------------------------------------------- shared resources
@st.cache_resource
def run_lock() -> threading.Lock:
    """One painting at a time: the canvas is shared by all visitors of the app."""
    return threading.Lock()


ACCESS_CODE = os.environ.get("APP_PASSWORD", "")  # optional; set it as a secret on Streamlit Cloud


# ---------------------------------------------------------------- stage callbacks
def go(stage: str) -> None:
    if stage == "form" and ss.get("subject"):
        ss.subject_input = ss.subject  # keep the last subject in the box
    ss.stage = stage


def use_example(text: str) -> None:
    ss.subject_input = text


def start_run() -> None:
    if ACCESS_CODE and ss.get("access_code", "") != ACCESS_CODE:
        ss.code_error = True
        return
    if ss.subject_input.strip():
        ss.subject = ss.subject_input.strip()
        ss.rounds_limit = ss.max_rounds  # widget values are cleared when the form is not shown
        ss.pop("result", None)
        ss.stage = "running"
    else:
        ss.form_error = True


# ---------------------------------------------------------------- pages
def page_landing() -> None:
    left, right = st.columns([1.15, 1], vertical_alignment="center")
    with left:
        marker("hero")
        html("<h1>Two AI agents.<br>One canvas.</h1>"
             "<p>Describe any picture. A <b>Painter</b> agent draws it with drawing tools, a "
             "<b>Critic</b> agent looks at the image and says what to fix, and they keep going, "
             "round after round, until the Critic is happy.</p>")
        st.button("Try it  →", key="try_it", on_click=go, args=("form",))
    with right:
        html(painter_svg())
    st.write("")
    a, b, c = st.columns(3)
    with a:
        marker("steps")
        html("<h3>1 · Describe it</h3><p>Type what you want to see, or pick an example.</p>")
    with b:
        html("<h3>2 · The Painter draws</h3><p>Rectangles, ellipses, arcs, polygons and stars on a 200×200 canvas.</p>")
    with c:
        html("<h3>3 · The Critic reviews</h3><p>It sees the picture, scores it and asks for fixes until it is good.</p>")


def page_form() -> None:
    html(f'<div class="aa-banner">{painter_svg()}<div><h2>What should they paint?</h2>'
         f'<p>Simple scenes made of clear shapes work best. A run takes a few minutes.</p></div></div>')
    pad_l, middle, pad_r = st.columns([0.02, 1, 0.02])
    with middle:
        marker("form")
        st.text_input("Subject", key="subject_input", label_visibility="collapsed",
                      placeholder="🔎  e.g. a red hot-air balloon over green hills")
        if ss.pop("form_error", False):
            st.warning("Please describe a picture first.")
        chips = st.columns(len(EXAMPLES))
        with chips[0]:
            marker("chips")
        for column, (label, text) in zip(chips, EXAMPLES):
            column.button(label, key=f"ex_{label}", on_click=use_example, args=(text,))
        if ACCESS_CODE:
            st.text_input("Access code", type="password", key="access_code",
                          help="This public demo uses a private API key, so painting needs an access code.")
            if ss.pop("code_error", False):
                st.warning("Wrong or missing access code.")
        slider_col, start_col = st.columns([3, 1], vertical_alignment="bottom")
        slider_col.slider("Maximum rounds", min_value=config.MIN_ROUNDS, max_value=config.MAX_ROUNDS,
                          key="max_rounds", help=f"The Critic may stop from round {config.MIN_ROUNDS} on.")
        with start_col:
            marker("start")
            st.button("Start painting", key="start", on_click=start_run)
    st.write("")
    st.button("← Back", key="back", on_click=go, args=("landing",))


def page_running() -> None:
    if ss.get("run_in_progress"):
        # The page was reloaded while a run was going on: that run was stopped by Streamlit.
        ss.run_in_progress = False
        ss.stage = "form"
        st.warning("The previous run was interrupted. Please start it again.")
        st.button("OK", on_click=go, args=("form",))
        return

    lock = run_lock()
    if not lock.acquire(blocking=False):
        st.warning("Someone else is painting right now. Please try again in a few minutes.")
        st.button("← Back", on_click=go, args=("form",))
        return
    try:
        _paint()
    finally:
        lock.release()


def _paint() -> None:
    query_bar(ss.subject, "running", animate=True)
    live, info = st.columns([1.25, 1])
    with live:
        marker("stage")
        now_col, best_col = st.columns(2)
        with now_col:
            html("<h3>Painting now</h3>")
            canvas_box = st.empty()
        with best_col:
            html("<h3>Best so far</h3>")
            best_box = st.empty()
        status_box = st.empty()
        notice_box = st.empty()
    with info:
        html("<h3>Critic score per round</h3>")
        chart_box = st.empty()
        html("<h3>Latest critique</h3>")
        critique_box = st.container(height=330).empty()
    status_box.info("The Painter is getting ready…")
    best_box.caption("The best version will appear here after the Critic's first review.")

    rounds: list[dict] = []

    async def consume() -> dict | None:
        steps = 0
        async for update in run_freestyle(ss.subject, max_rounds=ss.rounds_limit):
            kind = update["type"]
            if kind == "tool_call":
                steps += 1
                status_box.info(f"Round {len(rounds) + 1} · Painter step {steps}: {update['name']}")
            elif kind == "canvas":
                canvas_box.image(update["png"], width=290)
            elif kind == "painter_done":
                steps = 0
                rounds.append({"round": update["round"], "png": update["png"], "summary": update["summary"]})
                canvas_box.image(update["png"], caption=f"Round {update['round']}", width=290)
                status_box.info(f"Round {update['round']} · the Critic is looking at the drawing…")
            elif kind == "critique" and rounds:
                rounds[-1]["critique"], rounds[-1]["score"] = update["text"], update["score"]
                critique_box.markdown(update["text"])
                score_chart(rounds, chart_box)
                if update["score"] is not None:
                    status_box.info(f"Round {update['round']} scored {update['score']:g}/10 · next round…")
            elif kind == "best":
                rounds[-1]["kept"] = True
                if update.get("png"):
                    best_box.image(update["png"], width=290,
                                   caption=f"Round {update['round']} · {update['score']:g}/10")
                notice_box.success(f"Round {update['round']} is the best version so far.")
            elif kind == "reverted":
                rounds[-1]["kept"] = False
                notice_box.warning(f"Round {update['round']} ({update['score']:g}/10) was not better than round "
                                   f"{update['best_round']} ({update['best_score']:g}/10), so it is discarded: "
                                   f"the next round continues from round {update['best_round']}.")
            elif kind == "stopped":
                status_box.success(f"The Critic stopped after round {update['round']}.")
            elif kind == "error":
                status_box.error(f"The run stopped early: {update['message']}")
            elif kind == "finished":
                return {
                    "rounds": update["rounds"], "best_round": update["best_round"],
                    "best_score": update["best_score"],
                    "final_png": Path(update["final"]).read_bytes(),
                    "gif": update["gif"].read_bytes() if update.get("gif") else None,
                    "zip": zip_folder(update["output_dir"]),
                }
        return None

    ss.run_in_progress = True
    try:
        result = asyncio.run(consume())
    finally:
        ss.run_in_progress = False
    ss.result, ss.rounds, ss.stage = result, rounds, "done"
    st.rerun()


def page_done() -> None:
    query_bar(ss.subject, "done", animate=False)
    result, rounds = ss.get("result"), ss.get("rounds", [])
    if not result:
        st.error("No result was produced.")
        st.button("Try again", on_click=go, args=("form",))
        return
    final_col, gif_col, info_col = st.columns([1, 1, 1])
    with final_col:
        marker("result")
        html("<h3>Final painting</h3>")
        st.image(result["final_png"], width=320)
        st.download_button("⬇ final.png", result["final_png"], "final.png", "image/png")
    with gif_col:
        html("<h3>How it grew</h3>")
        if result.get("gif"):
            st.image(result["gif"], width=320)
            st.download_button("⬇ progress.gif", result["gif"], "progress.gif", "image/gif")
    with info_col:
        best = f"{result['best_score']:g}/10" if result.get("best_score") is not None else "–"
        html(f"<h3>Summary</h3><p>Rounds: <b>{result['rounds']}</b><br>"
             f"Best: <b>round {result['best_round']}</b> with <b>{best}</b></p>")
        score_chart(rounds, st)
        st.download_button("⬇ all files (.zip)", result["zip"], "art_agents_run.zip", "application/zip")
    st.write("")
    again, _ = st.columns([1, 3])
    with again:
        marker("start")
        st.button("🎨  Paint something else", key="again", on_click=go, args=("form",))
    show_history(rounds)


# ---------------------------------------------------------------- main
html(CSS)
top_bar()
{"landing": page_landing, "form": page_form, "running": page_running, "done": page_done}[ss.stage]()
