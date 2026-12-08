"""Step 3: run the Painter alone for one turn (no vision, no critic yet).

Run:  python test_painter.py
Saves test_output/painter_test.png
"""
import asyncio
from pathlib import Path

import config  # noqa: F401  (load .env and network settings first)
from google.adk.runners import InMemoryRunner
from google.genai import types

from agents import create_painter
from canvas import canvas

APP_NAME = "painter_test"
USER_ID = "student"


async def main() -> None:
    runner = InMemoryRunner(agent=create_painter(), app_name=APP_NAME)
    session = await runner.session_service.create_session(app_name=APP_NAME, user_id=USER_ID)
    message = types.Content(role="user", parts=[types.Part(text="Start drawing the subject on the empty canvas.")])

    tool_calls = 0
    async for event in runner.run_async(user_id=USER_ID, session_id=session.id, new_message=message):
        for call in event.get_function_calls():
            tool_calls += 1
            print(f"  -> {call.name}({dict(call.args)})")
        for response in event.get_function_responses():
            print(f"     <- {response.response}")
        if event.content and event.content.parts:
            for part in event.content.parts:
                if part.text and part.text.strip():
                    print(f"\n[{event.author}] {part.text.strip()}\n")

    path = canvas.save(Path("test_output") / "painter_test.png")
    print(f"Tool calls: {tool_calls}. Saved {path}")


if __name__ == "__main__":
    asyncio.run(main())
