"""Step 4: prove the model really SEES the canvas.

We draw known shapes ourselves, then ask an agent (no tools) to describe them.
If it names the right shapes, colors and positions, vision works.

Run:  python test_vision.py
"""
import asyncio

import config  # noqa: F401  (load .env and network settings first)
from google.adk.agents import LlmAgent
from google.adk.runners import InMemoryRunner
from google.genai import types

from callbacks import show_canvas_to_model
from config import make_model
from tools import draw_ellipse, draw_polygon, draw_rectangle, fill_background

APP_NAME = "vision_test"
USER_ID = "student"


async def main() -> None:
    # A scene the model has never been told about.
    fill_background("white")
    draw_ellipse(150, 50, 25, 25, "red")                   # red circle, top-right
    draw_polygon("20,180; 60,110; 100,180", "green")       # green triangle, bottom-left
    draw_rectangle(120, 130, 60, 40, "blue")               # blue rectangle, bottom-right

    viewer = LlmAgent(
        name="viewer",
        model=make_model(),
        instruction="You look at images of a 200x200 canvas and describe them precisely.",
        before_model_callback=show_canvas_to_model,
    )
    runner = InMemoryRunner(agent=viewer, app_name=APP_NAME)
    session = await runner.session_service.create_session(app_name=APP_NAME, user_id=USER_ID)
    question = ("List every shape on the canvas: its type, color, and approximate position "
                "(e.g. top-left) with rough pixel coordinates.")
    message = types.Content(role="user", parts=[types.Part(text=question)])

    async for event in runner.run_async(user_id=USER_ID, session_id=session.id, new_message=message):
        if event.content and event.content.parts:
            for part in event.content.parts:
                if part.text:
                    print(f"[{event.author}] {part.text}")

    print("\nExpected: red circle top-right (~150,50), green triangle bottom-left, "
          "blue rectangle bottom-right (~120-180, 130-170).")


if __name__ == "__main__":
    asyncio.run(main())
