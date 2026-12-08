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

    def to_model_view_png(self, scale: int = 3, grid: bool = False, grid_step: int = 50) -> bytes:
        """Upscaled copy of the canvas for the models (the saved round images stay 200x200).

        grid=False: a clean view, for judging what is really drawn.
        grid=True: a dotted magenta coordinate grid with labels every 50 px, only for reading
        positions. The grid is dotted and magenta so it cannot be mistaken for a drawn shape.
        """
        view = self.image.resize((self.size * scale, self.size * scale), Image.NEAREST)
        if grid:
            draw = ImageDraw.Draw(view)
            color = (255, 0, 255)
            for value in range(grid_step, self.size, grid_step):
                p = value * scale
                for q in range(0, view.width, 8):  # dotted lines
                    draw.line([(p, q), (p, q + 3)], fill=color, width=1)
                    draw.line([(q, p), (q + 3, p)], fill=color, width=1)
                draw.text((p + 3, 3), str(value), fill=color)  # x labels (top)
                draw.text((3, p + 3), str(value), fill=color)  # y labels (left)
        buffer = BytesIO()
        view.save(buffer, format="PNG")
        return buffer.getvalue()


    def crop_png(self, left: int, top: int, right: int, bottom: int, scale: int = 4) -> bytes:
        """Enlarged crop of one region (right/bottom exclusive), for close inspection."""
        region = self.image.crop((left, top, right, bottom))
        region = region.resize((region.width * scale, region.height * scale), Image.NEAREST)
        buffer = BytesIO()
        region.save(buffer, format="PNG")
        return buffer.getvalue()


# The one canvas shared by the tools and callbacks.
canvas = Canvas()
