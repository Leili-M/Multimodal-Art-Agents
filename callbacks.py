"""ADK callbacks.

- show_canvas_to_model (before_model, Painter): gives the Painter eyes.
- show_canvas_to_critic (before_model, Critic): current drawing (clean + grid), 4 zoomed
  quarters, previous best.
- start_round (before_agent, Painter): round counter, chooses the version to improve
  (the best so far) and prepares the Painter's program + feedback.
- save_round_image (after_agent, Painter): one PNG per round + the round's drawing program.
- record_score (after_agent, Critic): reads the Critic's SCORE and remembers the best version.
- ensure_exit_call (after_model, Critic): if the Critic writes "DECISION: STOP" but the model
  forgets the actual tool call, add the exit_loop call the Critic asked for.
- block_early_exit (before_tool, Critic): the Critic may not stop before MIN_ROUNDS.
"""
import re
from pathlib import Path

from google.genai import types

from canvas import canvas
from config import MIN_ROUNDS, OUTPUT_DIR
from logger import log
from tools import replay

CLEAN_NOTE = "the drawing, enlarged 3x, exactly as it is (use this to judge what is really drawn):"
GRID_NOTE = ("the same drawing at 2x with a dotted MAGENTA coordinate grid every 50 px; the grid and "
             "labels are NOT part of the drawing, use this image only to read coordinates:")


def _canvas_parts(label: str) -> list:
    """Two views of the current canvas: clean (to judge) and with a grid (to read coordinates)."""
    return [
        types.Part(text=f"{label}: {CLEAN_NOTE}"),
        types.Part.from_bytes(data=canvas.to_model_view_png(scale=3), mime_type="image/png"),
        types.Part(text=f"{label}: {GRID_NOTE}"),
        types.Part.from_bytes(data=canvas.to_model_view_png(scale=2, grid=True), mime_type="image/png"),
    ]


STOP_PATTERN = re.compile(r"DECISION:\s*\**\s*STOP", re.IGNORECASE)
SCORE_PATTERN = re.compile(r"SCORE:\s*\**\s*(\d+(?:\.\d+)?)", re.IGNORECASE)

# Image of the best-scoring version so far (kept in memory; session state holds only text).
_best_view_png: bytes | None = None


# Four overlapping 120x120 regions (they overlap by 40 px, so nothing is cut in half).
ZOOM_REGIONS = {
    "top-left": (0, 0, 120, 120),
    "top-right": (80, 0, 200, 120),
    "bottom-left": (0, 80, 120, 200),
    "bottom-right": (80, 80, 200, 200),
}


def _zoom_parts() -> list:
    """Close-up views (4x) of the four quarters of the canvas, for checking small details."""
    parts = []
    for name, (left, top, right, bottom) in ZOOM_REGIONS.items():
        parts += [
            types.Part(text=f"ZOOM {name} (canvas x {left}-{right - 1}, y {top}-{bottom - 1}), enlarged 4x:"),
            types.Part.from_bytes(data=canvas.crop_png(left, top, right, bottom), mime_type="image/png"),
        ]
    return parts


def show_canvas_to_model(callback_context, llm_request):
    """before_model_callback (Painter): attach the current canvas to the model request.

    It runs right before EVERY model call, so the Painter sees the result of each step.
    The images are google.genai types.Part objects with inline_data; LiteLLM converts them
    to the OpenAI vision format. They are added only to this one request, not to the session
    history, so the model always sees the latest canvas and old images do not pile up.
    """
    llm_request.contents.append(types.Content(role="user", parts=_canvas_parts("CURRENT CANVAS")))
    return None  # None = continue with the (modified) request


def show_canvas_to_critic(callback_context, llm_request):
    """before_model_callback (Critic): previous best version, current version, and 4 zoomed quarters.

    Seeing both versions lets the Critic judge visually whether this round improved the drawing;
    the zoomed quarters let it check small details (a model easily overlooks a few pixels).
    The request is rebuilt so the Critic gets only images, not the Painter's text.
    """
    state = callback_context.state
    parts = []
    best_round = state.get("best_round")
    if _best_view_png is not None and best_round not in (None, state.get("round")):
        parts += [
            types.Part(text=f"PREVIOUS BEST VERSION (round {best_round}, your score "
                            f"{state.get('best_score', 0):g}/10), enlarged 3x, for comparison only:"),
            types.Part.from_bytes(data=_best_view_png, mime_type="image/png"),
        ]
    label = f"CURRENT VERSION (round {state.get('round', '?')}, the one you score now)"
    parts += _canvas_parts(label)  # clean view + grid view (to measure positions)
    parts += _zoom_parts()
    parts.append(types.Part(text="Evaluate the CURRENT VERSION now, in the required format."))
    # The Critic sees ONLY the images (plus its own tool calls of this turn, if any): the
    # Painter's text summary is removed, so self-praise like "the drawing is perfect" cannot
    # bias the visual judgement.
    own_tool_turns = [c for c in llm_request.contents
                      if c.parts and any(p.function_call or p.function_response for p in c.parts)]
    llm_request.contents = [types.Content(role="user", parts=parts)] + own_tool_turns
    return None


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
            f"{state.get('critic_report') or state.get('critique', '')}"
        )
    else:
        state["previous_steps"] = "\n".join(canvas.history)
        state["feedback_for_painter"] = state.get("critic_report") or state.get("critique", "")
    if state.get("unchanged"):
        state["feedback_for_painter"] += (
            "\n\nWARNING: in the last round you repeated exactly the same drawing steps, so the "
            "image did not change at all. This round you MUST visibly change the drawing. If the "
            "Critic says something is missing that you think is already there, make it clearly "
            "more visible (bigger, brighter or more contrasting) instead of repeating it.")
    state["critic_report"] = ""  # the Critic writes a fresh report for this round
    return None


def save_round_image(callback_context):
    """after_agent_callback (Painter): save this round's drawing and its program."""
    state = callback_context.state
    # main.py uses output/; the free-subject mode (freestyle.py) sets its own folder in state.
    output_dir = Path(state.get("output_dir") or OUTPUT_DIR)
    path = canvas.save(output_dir / f"round_{state['round']:03d}.png")
    state["current_steps"] = "\n".join(canvas.history)
    state["unchanged"] = state["round"] > 1 and state["current_steps"] == state.get("previous_steps")
    log(f"[system] Saved {path.name} ({len(canvas.history)} drawing steps"
        f"{', IDENTICAL to the previous version' if state['unchanged'] else ''})")
    return None


def record_score(callback_context):
    """after_agent_callback (Critic): remember the best-scoring version."""
    state = callback_context.state
    report = state.get("critic_report") or state.get("critique", "") or ""
    match = SCORE_PATTERN.search(report)
    if not match:
        log("[system] No SCORE found in the critique.")
        return None
    score = float(match.group(1))
    state["last_score"] = score
    if score >= state.get("best_score", -1):
        state["stale_rounds"] = 0
        global _best_view_png
        _best_view_png = canvas.to_model_view_png(scale=3)
        state["best_score"] = score
        state["best_round"] = state.get("round", 0)
        state["best_steps"] = state.get("current_steps", "")
        state["best_critique"] = report
    else:
        state["stale_rounds"] = state.get("stale_rounds", 0) + 1  # used by the free-subject Critic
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


def ensure_exit_call(callback_context, llm_response):
    """after_model_callback (Critic): turn a written STOP decision into the real tool call.

    Some model servers let Gemma write "DECISION: STOP" (and even "exit_loop()") as plain text
    instead of emitting a function call. The decision is still the Critic's own; this only adds
    the exit_loop function call it intended, so ADK runs the tool (and block_early_exit still
    applies). Returning the modified response replaces the model's response.
    """
    content = llm_response.content
    if not content or not content.parts:
        return None
    text = "".join(part.text or "" for part in content.parts)
    if SCORE_PATTERN.search(text):
        # Keep the full evaluation, even if a later short reply (after a tool result) replaces
        # the agent's output_key value.
        callback_context.state["critic_report"] = text
    if any(part.function_call for part in content.parts):
        return None  # the model already called a tool
    if not STOP_PATTERN.search(text) or callback_context.state.get("round", 0) < MIN_ROUNDS:
        return None  # no stop decision, or too early to stop anyway
    log("[system] The Critic wrote DECISION: STOP without calling the tool; adding the exit_loop call.")
    content.parts.append(types.Part(function_call=types.FunctionCall(name="exit_loop", args={})))
    return llm_response
