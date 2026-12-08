"""Agent definitions."""
from google.adk.agents import LlmAgent

from callbacks import show_canvas_to_model
from config import make_model
from prompts import PAINTER_INSTRUCTION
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
