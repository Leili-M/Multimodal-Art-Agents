"""ADK callbacks: give the agents eyes.

`show_canvas_to_model` runs right before EVERY model call of an agent. It appends the
current canvas as an image part (google.genai types.Part with inline_data) to the
request. LiteLLM converts it to the OpenAI vision format (image_url), so the
multimodal model really looks at the drawing.

The image is added only to that one request, not to the session history, so the
model always sees the latest canvas and old images do not pile up.
"""
from google.genai import types

from canvas import canvas

VIEW_NOTE = (
    "This is the CURRENT canvas (shown at 2x size with a light grey coordinate grid every "
    "50 pixels; the grid and numbers are NOT part of the drawing, they only help you read "
    "coordinates in the real 200x200 canvas)."
)


def show_canvas_to_model(callback_context, llm_request):
    """before_model_callback: attach the current canvas image to the model request."""
    image_part = types.Part.from_bytes(data=canvas.to_model_view_png(), mime_type="image/png")
    llm_request.contents.append(
        types.Content(role="user", parts=[types.Part(text=VIEW_NOTE), image_part])
    )
    return None  # None = continue with the (modified) request
