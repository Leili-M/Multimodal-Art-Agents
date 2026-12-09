"""Free-subject mode: the same Painter-Critic system, for ANY subject the user types.

This is an EXTRA on top of the assignment. The assignment run is still `python main.py`
(rocket subject, results in output/). This module does not change that run:
  - it builds its own Painter, Critic and LoopAgent with general instructions
    (no rocket-specific checklist, no reference layout),
  - it reuses the same drawing tools, callbacks, rules (minimum 5 rounds, best version,
    exit_loop) and model settings,
  - its Critic may also stop when the drawing stops improving (3 rounds in a row not better
    than the best version, best score at least 7),
  - it writes its results to studio_output/<timestamp>/, never to output/.

Run from the command line:
  python freestyle.py "a lighthouse on a rocky island at night, with a beam of light over the sea"
or use the Streamlit app (app.py), which calls run_freestyle() below.
"""
import asyncio
import sys
import time
import warnings
from pathlib import Path

import config  # noqa: F401  (load .env and network settings first)
from google.adk.agents import LlmAgent, LoopAgent
from google.adk.runners import InMemoryRunner
from google.adk.tools import exit_loop
from google.genai import types
from PIL import Image

import logger
from callbacks import (
    SCORE_PATTERN,
    block_early_exit,
    ensure_exit_call,
    record_score,
    save_round_image,
    show_canvas_to_critic,
    show_canvas_to_model,
    start_round,
)
from canvas import canvas
from config import MAX_ROUNDS, MIN_ROUNDS, make_model
from prompts import PAINTER_INSTRUCTION, SUBJECT
from tools import PAINTER_TOOLS, replay

warnings.filterwarnings("ignore", category=DeprecationWarning)  # LoopAgent notice in ADK 2.x

STUDIO_DIR = Path(__file__).parent / "studio_output"
APP_NAME = "painter_critic_freestyle"
USER_ID = "user"


# ---------------------------------------------------------------- instructions
def _clean(subject: str) -> str:
    """User text goes into an ADK instruction template: curly braces would be read as
    state placeholders, so they are replaced."""
    return subject.strip().replace("{", "(").replace("}", ")")


def build_painter_instruction(subject: str) -> str:
    """The assignment Painter instruction with the user's subject instead of the rocket."""
    text = PAINTER_INSTRUCTION.replace(SUBJECT, _clean(subject))
    return text.replace(
        "- A rocket flame should be bold and layered, and must end well above the bottom edge.\n", "")


def build_critic_instruction(subject: str) -> str:
    return f"""
You are the CRITIC, a strict and experienced art teacher. You evaluate a digital drawing that a
Painter agent made on a 200x200 pixel canvas. You do NOT draw; you only judge images and give feedback.

THE PAINTER WAS ASKED TO DRAW:
{_clean(subject)}

YOU CAN SEE THE CANVAS:
You are shown the CURRENT version of the drawing (the one you score) enlarged 3x, then the same
drawing with a dotted MAGENTA coordinate grid every 50 px (the grid is NOT part of the drawing; use
it to measure where each part starts and ends), followed by four ZOOMED close-ups (4x) of its
quarters, each labelled with its canvas coordinate range. Use the zooms to check small parts
before you call anything missing or wrong. From round 2 on you also see the PREVIOUS BEST version
first, so you can compare them. Base your feedback ONLY on what you see in the images.
Coordinates: (0,0) is the TOP-LEFT corner, x grows to the right, y grows DOWNWARD.
This is round {{round?}} (maximum {MAX_ROUNDS}).

HOW TO EVALUATE (look at the images for a while before answering):
- First identify the 3-7 MAIN ELEMENTS the subject asks for (objects, background, important details).
- Check each element separately: present? recognizable? correct shape, size, color, position?
- Look for MISTAKES: shapes sticking out of the object they belong to, stray or floating shapes,
  parts that should touch but do not, unwanted overlaps, objects cut off at the canvas edge,
  odd proportions, shadows that look like separate objects.
- Composition, balance and use of space, color, contrast, depth and level of detail.
- Compare with the previous best version: better, the same, or worse?
- Give coordinates in canvas pixels (0-199). Never suggest adding something that already exists.

SCORING RULES (be strict):
1-3: elements missing or unrecognizable. 4-5: all present but crude or badly placed.
6-7: recognizable, with clear problems. 8: good, small issues left. 9: very good, tiny polish left.
10: flawless; only if the checklist has no FIX or MISSING item. A clearly visible mistake means
at most 7. A first drawing is rarely above 6-7.

ANSWER IN EXACTLY THIS FORMAT:
CHECKLIST:
- <element 1>: <OK / FIX / MISSING> - <short note>
- <element 2>: <OK / FIX / MISSING> - <short note>
- ... (one line per main element)
- Composition (balance, no overlaps, nothing sticking out or cut off): <OK / FIX> - <short note>
COMPARISON WITH PREVIOUS BEST: <better / same / worse, and why> (write "first round" in round 1)
SCORE: <1-10>/10
WHAT WORKS WELL:
- <2-4 short points>
WHAT SHOULD CHANGE:
- <the 2-4 most important problems, most important first>
SUGGESTIONS FOR NEXT ROUND:
1. <a concrete instruction with position (pixels), size and color>
2. ...
(give 2-4 numbered suggestions)

WHEN TO STOP:
You may not stop before round {MIN_ROUNDS}; the system refuses an earlier stop.
Stop if the SCORE is 8 or higher, every checklist item is OK (at most one small FIX), and
nothing in WHAT SHOULD CHANGE is a major problem.
Also stop if the drawing has stopped improving: rounds in a row that did NOT beat the best version
so far (this round not counted yet): {{stale_rounds?}}. If that number is 2 or more, this round is
not better than the previous best either, and the best version scored at least 7, further rounds
are unlikely to help (the best version is kept automatically).
To stop, end with "DECISION: STOP" and call the exit_loop tool. In every other case end with
"DECISION: CONTINUE" and do NOT call any tool.
"""


# ---------------------------------------------------------------- agents
def create_freestyle_loop(subject: str, max_rounds: int = MAX_ROUNDS) -> LoopAgent:
    """Same structure and callbacks as agents.py, with general instructions for any subject."""
    painter = LlmAgent(
        name="painter",
        model=make_model(),
        description="Draws and refines the artwork on the 200x200 canvas using drawing tools.",
        instruction=build_painter_instruction(subject),
        tools=PAINTER_TOOLS,
        output_key="painter_summary",
        include_contents="none",
        before_agent_callback=start_round,
        before_model_callback=show_canvas_to_model,
        after_agent_callback=save_round_image,
    )
    critic = LlmAgent(
        name="critic",
        model=make_model(),
        description="Looks at the canvas image and gives structured feedback, or stops the loop.",
        instruction=build_critic_instruction(subject),
        tools=[exit_loop],
        output_key="critique",
        include_contents="none",
        before_model_callback=show_canvas_to_critic,
        after_model_callback=ensure_exit_call,
        before_tool_callback=block_early_exit,
        after_agent_callback=record_score,
    )
    return LoopAgent(
        name="freestyle_loop",
        description="One iteration = one round: the Painter draws, then the Critic reviews.",
        sub_agents=[painter, critic],
        max_iterations=max(MIN_ROUNDS, min(MAX_ROUNDS, max_rounds)),
    )


# ---------------------------------------------------------------- running
def _make_gif(output_dir: Path) -> Path | None:
    rounds = sorted(output_dir.glob("round_*.png"))
    if not rounds:
        return None
    frames = [Image.open(p).convert("RGB").resize((400, 400), Image.NEAREST) for p in rounds]
    gif = output_dir / "progress.gif"
    frames[0].save(gif, save_all=True, append_images=frames[1:],
                   duration=[800] * (len(frames) - 1) + [2500], loop=0)
    return gif


async def run_freestyle(subject: str, max_rounds: int = MAX_ROUNDS, output_dir: Path | None = None):
    """Run the loop for one subject and yield progress updates (dicts) for a UI or the terminal.

    Update types: start, tool_call, canvas (live PNG bytes after a drawing step),
    painter_done, critique, best (a new best version), reverted (the round was not better, the
    next round continues from the best version), stopped, error, finished.
    One single run_async call: the LoopAgent drives all rounds.
    """
    output_dir = output_dir or STUDIO_DIR / time.strftime("%Y%m%d_%H%M%S")
    output_dir.mkdir(parents=True, exist_ok=True)
    logger.start(output_dir / "conversation_log.txt")
    logger.log(f"SUBJECT: {subject}")
    canvas.reset()

    runner = InMemoryRunner(agent=create_freestyle_loop(subject, max_rounds), app_name=APP_NAME)
    session = await runner.session_service.create_session(
        app_name=APP_NAME, user_id=USER_ID, state={"output_dir": str(output_dir)})
    yield {"type": "start", "output_dir": output_dir}

    message = types.Content(role="user", parts=[types.Part(text=f"Please draw: {_clean(subject)}")])
    round_no = 0
    round_png: dict[int, bytes] = {}
    best = {"round": None, "score": -1.0}
    try:
        async for event in runner.run_async(user_id=USER_ID, session_id=session.id, new_message=message):
            calls = event.get_function_calls()
            for call in calls:
                logger.log(f"  [{event.author.upper()}] -> {call.name}({dict(call.args or {})})")
                if event.author == "painter":
                    yield {"type": "tool_call", "name": call.name, "args": dict(call.args or {})}
            if event.author == "painter" and event.get_function_responses():
                yield {"type": "canvas", "png": canvas.to_model_view_png(scale=2)}
            text = "".join(p.text or "" for p in (event.content.parts if event.content else []) if p.text)
            if text.strip():
                logger.log(f"\n[{event.author.upper()}]\n{text.strip()}\n")
                if event.author == "painter" and not calls:
                    round_no += 1
                    round_png[round_no] = canvas.to_model_view_png(scale=2)
                    yield {"type": "painter_done", "round": round_no, "summary": text.strip(),
                           "png": round_png[round_no]}
                elif event.author == "critic":
                    match = SCORE_PATTERN.search(text)
                    score = float(match.group(1)) if match else None
                    yield {"type": "critique", "round": round_no, "text": text.strip(), "score": score}
                    if score is not None and score >= best["score"]:
                        best.update(round=round_no, score=score)
                        yield {"type": "best", "round": round_no, "score": score, "png": round_png.get(round_no)}
                    elif score is not None:
                        # Same rule as callbacks.start_round: the next round restarts from the best version.
                        yield {"type": "reverted", "round": round_no, "score": score,
                               "best_round": best["round"], "best_score": best["score"]}
            if event.actions and event.actions.escalate:
                logger.log("[system] The Critic called exit_loop: drawing finished.")
                yield {"type": "stopped", "round": round_no}
    except Exception as error:  # keep what was made so far
        logger.log(f"[system] Run stopped early by an error: {type(error).__name__}: {str(error)[:300]}")
        yield {"type": "error", "message": f"{type(error).__name__}: {str(error)[:300]}"}

    state = (await runner.session_service.get_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=session.id)).state
    if state.get("best_steps"):
        replay(state["best_steps"])
    final = canvas.save(output_dir / "final.png")
    gif = _make_gif(output_dir)
    logger.log(f"Finished after {state.get('round', 0)} round(s). "
               f"Best: round {state.get('best_round')} with {state.get('best_score', 0):g}/10.")
    yield {"type": "finished", "rounds": state.get("round", 0), "best_round": state.get("best_round"),
           "best_score": state.get("best_score"), "final": final, "gif": gif, "output_dir": output_dir}


async def _cli(subject: str) -> None:
    async for update in run_freestyle(subject):
        if update["type"] == "finished":
            print(f"\nResults in {update['output_dir']}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit('Usage: python freestyle.py "your subject"')
    asyncio.run(_cli(" ".join(sys.argv[1:])))
