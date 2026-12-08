"""Step 1: check that ADK + LiteLLM can talk to the Lehmus model.

Run:  python test_connection.py
"""
import asyncio

import config  # noqa: F401  (load .env and network settings first)
import google.adk
from google.adk.agents import LlmAgent
from google.adk.runners import InMemoryRunner
from google.genai import types

from config import make_model

APP_NAME = "connection_test"
USER_ID = "student"


async def main() -> None:
    print("ADK version:", google.adk.__version__)
    print(f"Provider: {config.PROVIDER}  model: {config.MODEL_ID}")

    agent = LlmAgent(
        name="hello_agent",
        model=make_model(),
        instruction="You are a helpful assistant. Answer in one short sentence.",
    )

    runner = InMemoryRunner(agent=agent, app_name=APP_NAME)
    session = await runner.session_service.create_session(app_name=APP_NAME, user_id=USER_ID)

    message = types.Content(role="user", parts=[types.Part(text="What is the capital of France?")])

    async for event in runner.run_async(user_id=USER_ID, session_id=session.id, new_message=message):
        if event.content and event.content.parts:
            for part in event.content.parts:
                if part.text:
                    print(f"[{event.author}] {part.text}")

    print("\nConnection OK ✅")


if __name__ == "__main__":
    asyncio.run(main())
