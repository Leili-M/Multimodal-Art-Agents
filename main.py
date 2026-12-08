"""Run the Painter-Critic system.

Run:  python main.py
Outputs (in output/):
  round_001.png, round_002.png, ...  one image per round
  final.png                          the best-scoring drawing
  progress.gif                       all rounds as an animation
  conversation_log.txt               the full Painter <-> Critic conversation
"""
import asyncio
import json
import warnings

import config  # noqa: F401  (load .env and network settings first)
from google.adk.runners import InMemoryRunner
from google.genai import types
from PIL import Image

from agents import create_art_loop
from canvas import canvas
from config import MAX_ROUNDS, MIN_ROUNDS, OUTPUT_DIR
from logger import log, start
from prompts import SUBJECT
from tools import replay

# ADK 2.x marks LoopAgent as deprecated (allowed for this assignment); keep the log clean.
warnings.filterwarnings("ignore", category=DeprecationWarning)

APP_NAME = "painter_critic"
USER_ID = "student"


def prepare_output_dir() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    for old in list(OUTPUT_DIR.glob("round_*.png")) + [OUTPUT_DIR / "final.png", OUTPUT_DIR / "progress.gif"]:
        old.unlink(missing_ok=True)


def short(value, limit: int = 160) -> str:
    text = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
    return text if len(text) <= limit else text[:limit] + "..."


def log_event(event) -> None:
    """Write one ADK event (text, tool call or tool result) to the log."""
    who = event.author.upper()
    for call in event.get_function_calls():
        log(f"  [{who}] -> {call.name}({short(dict(call.args or {}))})")
    for response in event.get_function_responses():
        log(f"  [{who}] <- {response.name}: {short(response.response)}")
    if event.content and event.content.parts:
        for part in event.content.parts:
            if part.text and part.text.strip():
                log(f"\n[{who}]\n{part.text.strip()}\n")
    if event.actions and event.actions.escalate:
        log("[system] The Critic called exit_loop: drawing finished.")


def make_progress_gif() -> None:
    rounds = sorted(OUTPUT_DIR.glob("round_*.png"))
    if not rounds:
        return
    frames = [Image.open(p).convert("RGB").resize((400, 400), Image.NEAREST) for p in rounds]
    durations = [800] * (len(frames) - 1) + [2500]  # hold the final image longer
    frames[0].save(OUTPUT_DIR / "progress.gif", save_all=True, append_images=frames[1:],
                   duration=durations, loop=0)


async def main() -> None:
    prepare_output_dir()
    start(OUTPUT_DIR / "conversation_log.txt")
    log(f"SUBJECT: {SUBJECT}")
    log(f"Max rounds: {MAX_ROUNDS}, the Critic may stop from round {MIN_ROUNDS}.")

    runner = InMemoryRunner(agent=create_art_loop(), app_name=APP_NAME)
    session = await runner.session_service.create_session(app_name=APP_NAME, user_id=USER_ID)
    message = types.Content(role="user", parts=[types.Part(text=f"Please draw: {SUBJECT}")])

    # One single run: the LoopAgent itself drives all rounds.
    try:
        async for event in runner.run_async(user_id=USER_ID, session_id=session.id, new_message=message):
            log_event(event)
    except Exception as error:  # e.g. the model server times out: keep what was made so far
        log(f"\n[system] Run stopped early by an error: {type(error).__name__}: {str(error)[:300]}")

    final_session = await runner.session_service.get_session(app_name=APP_NAME, user_id=USER_ID,
                                                             session_id=session.id)
    state = final_session.state
    if state.get("best_steps"):
        replay(state["best_steps"])  # final.png = the best-scoring version
    canvas.save(OUTPUT_DIR / "final.png")
    make_progress_gif()
    log(f"\n{'=' * 70}\nFinished after {state.get('round', 0)} round(s). "
        f"Best: round {state.get('best_round')} with {state.get('best_score', 0):g}/10 (saved as final.png).\n"
        f"Images, GIF and this log are in {OUTPUT_DIR}")


if __name__ == "__main__":
    asyncio.run(main())
