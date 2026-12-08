"""ADK callbacks.

- show_canvas_to_model (before_model, both agents): gives the agents eyes.
- start_round (before_agent, Painter): round counter, chooses the version to improve
  (the best so far) and prepares the Painter's program + feedback.
- save_round_image (after_agent, Painter): one PNG per round + the round's drawing program.
- record_score (after_agent, Critic): reads the Critic's SCORE and remembers the best version.
- block_early_exit (before_tool, Critic): the Critic may not stop before MIN_ROUNDS.
"""
import re

from google.genai import types

from canvas import canvas
from config import MIN_ROUNDS, OUTPUT_DIR
from logger import log
from tools import replay

VIEW_NOTE = (
    "This is the CURRENT canvas (shown at 2x size with a light grey coordinate grid every "
    "50 pixels; the grid and numbers are NOT part of the drawing, they only help you read "
    "coordinates in the real 200x200 canvas)."
)
SCORE_PATTERN = re.compile(r"SCORE:\s*\**\s*(\d+(?:\.\d+)?)", re.IGNORECASE)


def show_canvas_to_model(callback_context, llm_request):
    """before_model_callback: attach the current canvas image to the model request.

    It runs right before EVERY model call. The canvas is added as a google.genai
    types.Part with inline_data; LiteLLM converts it to the OpenAI vision format.
    The image is added only to this one request, not to the session history, so the
    model always sees the latest canvas and old images do not pile up.
    """
    image_part = types.Part.from_bytes(data=canvas.to_model_view_png(), mime_type="image/png")
    llm_request.contents.append(
        types.Content(role="user", parts=[types.Part(text=VIEW_NOTE), image_part])
    )
    return None  # None = continue with the (modified) request


def start_round(callback_context):
    """before_agent_callback (Painter): start a round from the best version so far."""
    state = callback_context.state
    state["round"] = state.get("round", 0) + 1
    log(f"\n{'=' * 30} ROUND {state['round']} {'=' * 30}")

    if state["round"] == 1:
        state["previous_steps"] = "(none: this is the first round)"
        state["feedback_for_painter"] = "(none: this is the first round)"
        return None

    best_round, last_round = state.get("best_round"), state["round"] - 1
    if best_round is not None and best_round != last_round:
        # The last round scored lower than the best one: go back to the best version.
        replay(state["best_steps"])
        log(f"[system] Round {last_round} scored {state.get('last_score')}/10, lower than round "
            f"{best_round} ({state['best_score']}/10). Continuing from round {best_round}.")
        state["previous_steps"] = state["best_steps"]
        state["feedback_for_painter"] = (
            f"{state['best_critique']}\n\n"
            f"NOTE: your last attempt (round {last_round}) made the drawing WORSE "
            f"({state.get('last_score')}/10 vs {state['best_score']}/10), so it was discarded and "
            f"the canvas was restored to round {best_round}. Apply the feedback above more carefully, "
            f"with a different approach. The Critic's comments on the failed attempt were:\n"
            f"{state.get('critique', '')}"
        )
    else:
        state["previous_steps"] = "\n".join(canvas.history)
        state["feedback_for_painter"] = state.get("critique", "")
    return None


def save_round_image(callback_context):
    """after_agent_callback (Painter): save this round's drawing and its program."""
    state = callback_context.state
    path = canvas.save(OUTPUT_DIR / f"round_{state['round']:03d}.png")
    state["current_steps"] = "\n".join(canvas.history)
    log(f"[system] Saved {path.name} ({len(canvas.history)} drawing steps)")
    return None


def record_score(callback_context):
    """after_agent_callback (Critic): remember the best-scoring version."""
    state = callback_context.state
    match = SCORE_PATTERN.search(state.get("critique", "") or "")
    if not match:
        log("[system] No SCORE found in the critique.")
        return None
    score = float(match.group(1))
    state["last_score"] = score
    if score >= state.get("best_score", -1):
        state["best_score"] = score
        state["best_round"] = state.get("round", 0)
        state["best_steps"] = state.get("current_steps", "")
        state["best_critique"] = state.get("critique", "")
    log(f"[system] Score {score:g}/10. Best so far: round {state['best_round']} "
        f"({state['best_score']:g}/10).")
    return None


def block_early_exit(tool, args, tool_context):
    """before_tool_callback (Critic): refuse exit_loop before MIN_ROUNDS rounds.

    Returning a dict skips the real tool and gives that dict to the model as the result.
    """
    current = tool_context.state.get("round", 0)
    if tool.name == "exit_loop" and current < MIN_ROUNDS:
        log(f"[system] exit_loop refused: round {current} < minimum {MIN_ROUNDS}")
        return {
            "status": "refused",
            "message": f"Too early to stop: this is round {current}, the minimum is {MIN_ROUNDS}. "
                       "The drawing continues; your feedback will be sent to the Painter.",
        }
    return None
