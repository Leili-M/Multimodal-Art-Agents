"""Agent definitions: Painter, Critic, and the LoopAgent that runs them in rounds.

Design pattern: a generator-critic (evaluator-optimizer) loop. The LoopAgent runs
[painter, critic] once per round. They communicate through shared session state:
  critic  -> state["critique"] -> state["feedback_for_painter"] -> painter instruction (next round)
  painter -> drawing steps (every successful tool call is recorded) -> state["previous_steps"],
             so the Painter edits its previous drawing "program" instead of patching pixels
The Critic only sees images of the canvas, never the Painter's text.
The Critic ends the loop with ADK's built-in exit_loop tool; max_iterations caps it at 30.
Callbacks keep the best-scoring version, so a worse round never becomes the new base.
"""
from google.adk.agents import LlmAgent, LoopAgent
from google.adk.tools import exit_loop

from callbacks import (
    block_early_exit,
    ensure_exit_call,
    record_score,
    save_round_image,
    show_canvas_to_critic,
    show_canvas_to_model,
    start_round,
)
from config import MAX_ROUNDS, make_model
from prompts import CRITIC_INSTRUCTION, PAINTER_INSTRUCTION
from tools import PAINTER_TOOLS


def create_painter() -> LlmAgent:
    return LlmAgent(
        name="painter",
        model=make_model(),
        description="Draws and refines the artwork on the 200x200 canvas using drawing tools.",
        instruction=PAINTER_INSTRUCTION,  # {round?}, {previous_steps?}, {feedback_for_painter?} from state
        tools=PAINTER_TOOLS,
        output_key="painter_summary",
        # Only this round's work is sent to the model: the canvas image and the critique
        # carry everything it needs, and the context does not grow over 30 rounds.
        include_contents="none",
        before_agent_callback=start_round,            # round counter, continue from the best version
        before_model_callback=show_canvas_to_model,   # the Painter sees the canvas
        after_agent_callback=save_round_image,        # round_XXX.png
    )


def create_critic() -> LlmAgent:
    return LlmAgent(
        name="critic",
        model=make_model(),
        description="Looks at the canvas image and gives structured, actionable feedback, or stops the loop.",
        instruction=CRITIC_INSTRUCTION,
        tools=[exit_loop],  # ADK built-in: ends the LoopAgent when the drawing is good enough
        output_key="critique",
        include_contents="none",  # no conversation history: the callback below supplies the input
        before_model_callback=show_canvas_to_critic,  # images only: current (clean, grid, zooms) + previous best
        after_model_callback=ensure_exit_call,       # STOP written in text -> real exit_loop call
        before_tool_callback=block_early_exit,       # no stop before MIN_ROUNDS
        after_agent_callback=record_score,           # remember the best version
    )


def create_art_loop() -> LoopAgent:
    return LoopAgent(
        name="painter_critic_loop",
        description="One iteration = one round: the Painter draws, then the Critic reviews.",
        sub_agents=[create_painter(), create_critic()],
        max_iterations=MAX_ROUNDS,
    )
