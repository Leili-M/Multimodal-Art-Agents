"""Step 5: run the Critic alone on an existing drawing.

Loads test_output/painter_test.png (made by test_painter.py) onto the canvas
and asks the Critic to evaluate it.

Run:  python test_critic.py
"""
import asyncio
from pathlib import Path

import config  # noqa: F401  (load .env and network settings first)
from google.adk.runners import InMemoryRunner
from google.genai import types

from agents import create_critic
from canvas import canvas

APP_NAME = "critic_test"
USER_ID = "student"
IMAGE = Path("test_output") / "painter_test.png"


async def main() -> None:
    if not IMAGE.exists():
        raise SystemExit(f"{IMAGE} not found. Run test_painter.py first.")
    canvas.load(IMAGE)

    runner = InMemoryRunner(agent=create_critic(), app_name=APP_NAME)
    session = await runner.session_service.create_session(app_name=APP_NAME, user_id=USER_ID)
    message = types.Content(role="user", parts=[types.Part(text="Evaluate the current drawing.")])

    stopped = False
    async for event in runner.run_async(user_id=USER_ID, session_id=session.id, new_message=message):
        for call in event.get_function_calls():
            print(f"  -> tool call: {call.name}")
        if event.actions and event.actions.escalate:
            stopped = True
        if event.content and event.content.parts:
            for part in event.content.parts:
                if part.text and part.text.strip():
                    print(f"[{event.author}]\n{part.text.strip()}\n")

    print("Critic decision:", "STOP (exit_loop called)" if stopped else "CONTINUE")


if __name__ == "__main__":
    asyncio.run(main())
