"""Step 2: test the canvas and drawing tools without any LLM.

Run:  python test_canvas.py
Creates test_output/test_canvas.png (clean image) and
test_output/test_canvas_model_view.png (what the models will see).
"""
from pathlib import Path

from canvas import canvas
from tools import draw_ellipse, draw_line, draw_polygon, draw_rectangle, fill_background

OUT = Path("test_output")

steps = [
    fill_background("skyblue"),
    draw_rectangle(0, 150, 200, 50, "forestgreen"),          # grass
    draw_ellipse(160, 40, 18, 18, "gold"),                    # sun
    draw_rectangle(50, 100, 70, 55, "#c8553d"),               # house wall
    draw_polygon("45,100; 85,65; 125,100", "saddlebrown"),    # roof
    draw_rectangle(75, 125, 18, 30, "#5b3a29"),               # door
    draw_line(0, 150, 199, 150, "darkgreen", 3),              # horizon line
    draw_polygon("oops", "red"),                              # deliberate error
    draw_rectangle(10, 10, 20, 20, "not-a-color"),            # deliberate error
]

for result in steps:
    print(result)

clean = canvas.save(OUT / "test_canvas.png")
(OUT / "test_canvas_model_view.png").write_bytes(canvas.to_model_view_png(scale=2, grid=True))
print(f"\nSaved {clean} and {OUT / 'test_canvas_model_view.png'}")
