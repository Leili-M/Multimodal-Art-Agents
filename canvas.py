"""The digital canvas (200x200) that the Painter draws on.

A single shared Canvas instance lives for the whole run. The drawing tools
(tools.py) modify it, callbacks save it to disk and show it to the models.
"""
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw

CANVAS_SIZE = 200
BACKGROUND = "white"


class Canvas:
    def __init__(self, size: int = CANVAS_SIZE, background: str = BACKGROUND):
        self.size = size
        self.image = Image.new("RGB", (size, size), background)
        self.draw = ImageDraw.Draw(self.image)
        self.history: list[str] = []  # successful tool calls since the last fill_background

    # ---------- helpers ----------
    @staticmethod
    def parse_color(color: str) -> tuple[int, int, int]:
        """Accepts names ('red'), hex ('#ff8800') or 'rgb(255,0,0)'. Raises ValueError."""
        return ImageColor.getrgb(color.strip())[:3]

    def clamp(self, value: float) -> int:
        """Keep coordinates inside the canvas."""
        return int(max(0, min(self.size - 1, round(value))))

    def reset(self, background: str = BACKGROUND) -> None:
        """Blank canvas and empty drawing history."""
        self.draw.rectangle([0, 0, self.size - 1, self.size - 1], fill=background)
        self.history.clear()

    def load(self, path: str | Path) -> None:
        """Replace the canvas content with an image from disk (used in tests)."""
        loaded = Image.open(path).convert("RGB").resize((self.size, self.size))
        self.image.paste(loaded)

    # ---------- output ----------
    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.image.save(path, format="PNG")
        return path

    def to_png_bytes(self) -> bytes:
        buffer = BytesIO()
        self.image.save(buffer, format="PNG")
        return buffer.getvalue()

    def to_model_view_png(self, scale: int = 2, grid_step: int = 50) -> bytes:
        """Upscaled copy with a light coordinate grid and labels.

        Only the models see this version. It helps the Painter place shapes at
        the right coordinates. The saved round images stay clean.
        """
        view = self.image.resize((self.size * scale, self.size * scale), Image.NEAREST)
        draw = ImageDraw.Draw(view)
        grid_color = (150, 150, 150)
        for value in range(grid_step, self.size, grid_step):
            p = value * scale
            draw.line([(p, 0), (p, view.height)], fill=grid_color, width=1)
            draw.line([(0, p), (view.width, p)], fill=grid_color, width=1)
            draw.text((p + 2, 2), str(value), fill=(90, 90, 90))  # x labels (top)
            draw.text((2, p + 2), str(value), fill=(90, 90, 90))  # y labels (left)
        buffer = BytesIO()
        view.save(buffer, format="PNG")
        return buffer.getvalue()


# The one canvas shared by the tools and callbacks.
canvas = Canvas()
