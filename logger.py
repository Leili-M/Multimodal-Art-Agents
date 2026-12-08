"""Tiny logger: prints to the terminal AND appends to the conversation log file."""
from pathlib import Path

_log_file: Path | None = None


def start(path: Path) -> None:
    global _log_file
    _log_file = path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("", encoding="utf-8")


def log(text: str = "") -> None:
    print(text, flush=True)
    if _log_file is not None:
        with _log_file.open("a", encoding="utf-8") as f:
            f.write(text + "\n")
