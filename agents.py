"""Agent definitions."""
from google.adk.agents import LlmAgent
from google.adk.tools import exit_loop

from callbacks import show_canvas_to_model
from config import make_model
from prompts import CRITIC_INSTRUCTION, PAINTER_INSTRUCTION
from tools import PAINTER_TOOLS


def create_painter() -> LlmAgent:
    return LlmAgent(
        name="painter",
        model=make_model(),
        description="Draws and refines the artwork on the 200x200 canvas using drawing tools.",
        instruction=PAINTER_INSTRUCTION,
        tools=PAINTER_TOOLS,
        output_key="painter_summary",
        before_model_callback=show_canvas_to_model,  # the Painter sees the canvas
    )


def create_critic() -> LlmAgent:
    return LlmAgent(
        name="critic",
        model=make_model(),
        description="Looks at the canvas image and gives structured, actionable feedback, or stops the loop.",
        instruction=CRITIC_INSTRUCTION,
        tools=[exit_loop],  # ADK built-in: ends the LoopAgent when the drawing is good enough
        output_key="critique",
        include_contents="none",  # judge only the image (+ painter note), not the whole tool-call history
        before_model_callback=show_canvas_to_model,  # the Critic sees the canvas
    )
