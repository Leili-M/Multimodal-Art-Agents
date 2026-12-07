"""Drawing tools for the Painter agent.

ADK turns each plain Python function into a tool: the name, type hints and
docstring become the description the model sees. Every tool draws many pixels
at once (shapes, not single pixels) so progress is visible each round.
Errors are returned as {"status": "error"} instead of raised, so the model can
read the message and correct its next call.
"""
from canvas import canvas

COORDS_HELP = "Coordinates are pixels on a 200x200 canvas: (0,0) is top-left, x grows right, y grows down."


def _ok(message: str) -> dict:
    return {"status": "success", "message": message}


def _error(message: str) -> dict:
    return {"status": "error", "message": message}


def fill_background(color: str) -> dict:
    """Fills the whole 200x200 canvas with one color, erasing everything on it.

    Use this first to set a background (e.g. sky), or to start over.

    Args:
        color: Color name ('skyblue'), hex ('#87ceeb') or 'rgb(135,206,235)'.
    """
    try:
        rgb = canvas.parse_color(color)
    except ValueError:
        return _error(f"Unknown color '{color}'.")
    canvas.draw.rectangle([0, 0, canvas.size - 1, canvas.size - 1], fill=rgb)
    return _ok(f"Canvas filled with {color}.")


def draw_rectangle(x: int, y: int, width: int, height: int, color: str, filled: bool = True) -> dict:
    """Draws a rectangle. Good for ground, walls, doors, windows, trunks.

    Args:
        x: Left edge (0-199).
        y: Top edge (0-199).
        width: Width in pixels.
        height: Height in pixels.
        color: Color name, hex ('#aa3300') or 'rgb(r,g,b)'.
        filled: True = solid shape, False = outline only.
    """
    try:
        rgb = canvas.parse_color(color)
    except ValueError:
        return _error(f"Unknown color '{color}'.")
    if width <= 0 or height <= 0:
        return _error("width and height must be positive.")
    x1, y1 = canvas.clamp(x), canvas.clamp(y)
    x2, y2 = canvas.clamp(x + width - 1), canvas.clamp(y + height - 1)
    if filled:
        canvas.draw.rectangle([x1, y1, x2, y2], fill=rgb)
    else:
        canvas.draw.rectangle([x1, y1, x2, y2], outline=rgb, width=2)
    return _ok(f"Rectangle drawn from ({x1},{y1}) to ({x2},{y2}) in {color}.")


def draw_ellipse(center_x: int, center_y: int, radius_x: int, radius_y: int, color: str, filled: bool = True) -> dict:
    """Draws an ellipse, or a circle when radius_x == radius_y. Good for sun, moon, tree crowns, clouds.

    Args:
        center_x: X of the center (0-199).
        center_y: Y of the center (0-199).
        radius_x: Horizontal radius in pixels.
        radius_y: Vertical radius in pixels.
        color: Color name, hex or 'rgb(r,g,b)'.
        filled: True = solid shape, False = outline only.
    """
    try:
        rgb = canvas.parse_color(color)
    except ValueError:
        return _error(f"Unknown color '{color}'.")
    if radius_x <= 0 or radius_y <= 0:
        return _error("radius_x and radius_y must be positive.")
    box = [center_x - radius_x, center_y - radius_y, center_x + radius_x, center_y + radius_y]
    if filled:
        canvas.draw.ellipse(box, fill=rgb)
    else:
        canvas.draw.ellipse(box, outline=rgb, width=2)
    return _ok(f"Ellipse drawn at ({center_x},{center_y}) with radii {radius_x}x{radius_y} in {color}.")


def draw_line(x1: int, y1: int, x2: int, y2: int, color: str, thickness: int = 2) -> dict:
    """Draws a straight line. Good for outlines, branches, sun rays, horizon, details.

    Args:
        x1: Start x (0-199).
        y1: Start y (0-199).
        x2: End x (0-199).
        y2: End y (0-199).
        color: Color name, hex or 'rgb(r,g,b)'.
        thickness: Line width in pixels (1-20).
    """
    try:
        rgb = canvas.parse_color(color)
    except ValueError:
        return _error(f"Unknown color '{color}'.")
    thickness = max(1, min(20, int(thickness)))
    canvas.draw.line([(x1, y1), (x2, y2)], fill=rgb, width=thickness)
    return _ok(f"Line drawn from ({x1},{y1}) to ({x2},{y2}) in {color}, thickness {thickness}.")


def draw_polygon(points: str, color: str, filled: bool = True) -> dict:
    """Draws a polygon through 3 or more points. Good for roofs, mountains, triangles, any custom shape.

    Args:
        points: Points as 'x1,y1; x2,y2; x3,y3; ...' for example '50,100; 100,60; 150,100'.
        color: Color name, hex or 'rgb(r,g,b)'.
        filled: True = solid shape, False = outline only.
    """
    try:
        rgb = canvas.parse_color(color)
    except ValueError:
        return _error(f"Unknown color '{color}'.")
    try:
        parsed = []
        for pair in points.replace("(", "").replace(")", "").split(";"):
            if pair.strip():
                px, py = pair.split(",")
                parsed.append((int(float(px)), int(float(py))))
    except ValueError:
        return _error("Could not read points. Use the format 'x1,y1; x2,y2; x3,y3'.")
    if len(parsed) < 3:
        return _error("A polygon needs at least 3 points.")
    if filled:
        canvas.draw.polygon(parsed, fill=rgb)
    else:
        canvas.draw.polygon(parsed, outline=rgb, width=2)
    return _ok(f"Polygon with {len(parsed)} points drawn in {color}.")


PAINTER_TOOLS = [fill_background, draw_rectangle, draw_ellipse, draw_line, draw_polygon]
