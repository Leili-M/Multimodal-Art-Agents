"""Shared configuration: loads .env and builds the LiteLLM model for ADK."""
import os
from pathlib import Path

from google.adk.models.lite_llm import LiteLlm


def load_env(path: str = ".env") -> None:
    """Minimal .env loader (no extra dependency). Existing env vars win."""
    env_file = Path(__file__).parent / path
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env()

API_KEY = os.environ.get("LEHMUS_API_KEY")
API_BASE = os.environ.get("LEHMUS_API_BASE", "https://api.lehmus-ai.oulu.fi/v1")
MODEL_ID = os.environ.get("LEHMUS_MODEL_ID", "jwwqblcgkizlhxjjbkcp")

if not API_KEY:
    raise RuntimeError("LEHMUS_API_KEY is missing. Create a .env file (see .env.example).")


def make_model() -> LiteLlm:
    """Gemma 4 31B on Lehmus, via LiteLLM's OpenAI-compatible route."""
    return LiteLlm(
        model=f"openai/{MODEL_ID}",
        api_base=API_BASE,
        api_key=API_KEY,
    )
