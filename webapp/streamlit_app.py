"""Entry point for Streamlit Community Cloud.

Streamlit Cloud reads the dependencies from the requirements.txt next to the entry file, so the
web app lives in this folder with its own webapp/requirements.txt (the assignment's root
requirements.txt stays unchanged). This file only runs ../app.py.
"""
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # so app.py can import config, freestyle, tools, ...

runpy.run_path(str(ROOT / "app.py"), run_name="__main__")
