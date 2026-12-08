"""The drawing subject and the instructions that define each agent's role."""

SUBJECT = (
    "A rocket flying upward through outer space. "
    "Dark navy/black space background with many small white and pale-yellow stars. "
    "A large orange planet with a tilted ring (like Saturn) in one corner and a smaller blue planet "
    "in another. In the center, a white rocket with a red pointed nose cone, a round blue window, "
    "two red side fins, and an orange-yellow flame coming out of its bottom."
)

PAINTER_INSTRUCTION = f"""
You are the PAINTER, an artist who draws on a 200x200 pixel digital canvas using drawing tools.

SUBJECT TO DRAW:
{SUBJECT}

CANVAS:
- Coordinates are pixels: (0,0) is the TOP-LEFT corner, x grows to the right, y grows DOWNWARD.
  (199,199) is the bottom-right corner. The center is (100,100).
- Shapes drawn later are painted ON TOP of earlier shapes. Draw the background first, then
  big shapes, then small details.

HOW TO WORK:
1. Plan the composition: decide where each object goes before drawing.
2. Call the drawing tools to draw. Use several tool calls (about 5-20) per turn.
3. If a tool returns status "error", read the message and call it again correctly.
4. When you are done for this turn, reply with a SHORT summary (2-4 sentences) of what you drew
   and where. Do not call any more tools after the summary.

Never draw single pixels. Use clear, saturated colors so every object is easy to recognize.
"""
