# Multimodal Art Agents: a Painter and a Critic built with Google ADK

Two LLM agents work together to draw a picture. A **Painter** draws on a 200x200 canvas by
calling drawing tools. A **Critic** looks at the rendered image and gives structured,
actionable feedback. They take turns in rounds until the Critic is satisfied and stops the
loop, or until 30 rounds have run.

Both agents use **Gemma 4 31B** (text and image input, tool calling) through ADK's LiteLLM
integration. The rounds are orchestrated with ADK's **`LoopAgent`**, and the Critic stops
them with ADK's built-in **`exit_loop`** tool.

[![Open the live app in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://multimodal-art-agents.streamlit.app)
**Live demo:** [multimodal-art-agents.streamlit.app](https://multimodal-art-agents.streamlit.app) (type any subject and watch the agents paint)

> **For grading:** the assignment solution is `python main.py` (rocket subject), and its results
> are in `output/`. The free-subject mode and the Streamlit app described in
> [Extra](#extra-not-part-of-the-assignment-any-subject-and-a-streamlit-app) are an optional
> addition. They reuse the same agents' tools and rules but do not change the assignment run or
> its results.

![Progress of the final run](output/progress.gif)

![All rounds of the final run with the Critic's scores](docs/final_run_rounds.png)

---

## Contents

1. [How to run](#how-to-run)
2. [Drawing subject (subject prompt)](#drawing-subject-subject-prompt)
3. [Design](#design)
4. [How the assignment requirements are met](#how-the-assignment-requirements-are-met)
5. [Results of the final run](#results-of-the-final-run)
6. [Observations](#observations)
7. [Extra (not part of the assignment): any subject and a Streamlit app](#extra-not-part-of-the-assignment-any-subject-and-a-streamlit-app)
8. [Project structure](#project-structure)

---

## How to run

Requirements: **Python 3.11 or newer**. The package versions are pinned in `requirements.txt`
(`google-adk==2.14.1`, `litellm==1.109.1`, `pillow==11.3.0`).

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env                 # Windows: copy .env.example .env
# open .env and fill in your API key(s)

python test_connection.py            # optional: checks that the model answers
python main.py                       # runs the Painter-Critic loop
```

### API keys and model endpoint

The keys are read from `.env`, which is listed in `.gitignore` and is never committed.
`.env.example` shows the variables. Two OpenAI-compatible endpoints serve the same model,
Gemma 4 31B, and you choose one with `MODEL_PROVIDER`:

| `MODEL_PROVIDER` | Endpoint | Key variable | Note |
|---|---|---|---|
| `bedrock` (default) | course replacement endpoint on AWS Bedrock (`google.gemma-4-31b`) | `AWS_BEARER_TOKEN_BEDROCK` | works from any network |
| `lehmus` | Lehmus AI (`jwwqblcgkizlhxjjbkcp`) | `LEHMUS_API_KEY` | university network / VPN only |

The final run used `bedrock`. The Lehmus server was often slow or unreachable while the
project was built (see [Observations](#observations)).

### Output

Everything is written to `output/`:

| File | Content |
|---|---|
| `round_001.png`, `round_002.png`, ... | the drawing after each round |
| `final.png` | the best-scoring version |
| `progress.gif` | all rounds as an animation |
| `conversation_log.txt` | the full Painter-Critic conversation: every tool call, every critique, every system event |

A run of the final version takes about 4-6 minutes on the Bedrock endpoint.

### Tests for the single parts

| Script | What it checks |
|---|---|
| `test_connection.py` | ADK + LiteLLM can reach the model |
| `test_canvas.py` | the drawing tools work, without an LLM |
| `test_vision.py` | the model really sees an image: it must describe shapes it was never told about |
| `test_painter.py` | the Painter alone, one round |
| `test_critic.py [image.png]` | the Critic alone, on any image |

---

## Drawing subject (subject prompt)

The Painter receives this subject (from `prompts.py`):

> A cartoon rocket flying upward through outer space, in a clean, colorful, flat illustration style.
> - Background: deep navy space (#070722) with many tiny white and pale-yellow stars, a few bigger
>   white stars, and one or two very subtle nebula clouds (only slightly lighter than the
>   background, e.g. #10103a, and not bigger than about 60x40 px).
> - Rocket (the main subject, large, in the center around x=100, from about y=40 to y=145):
>   white body with a light-grey shaded right side, a red pointed nose cone, a round blue window
>   with a grey frame and a tiny white highlight, a red stripe around the lower body, two red
>   triangular fins attached to the lower left and right sides of the body (clearly separate from
>   the stripe), a clearly visible grey bell-shaped engine nozzle under the body (a trapezoid about
>   26 px wide at the bottom and 16 px tall, with a dark outline), and a big layered flame (red
>   outside, then orange, yellow core) pointing down from the nozzle and ending in a point
>   around y=185, well above the bottom edge of the canvas.
> - A Saturn-like planet in the top-right corner (center around (158,44), radius about 24):
>   orange with two or three thin, curved darker bands across it, a shadow crescent on one side
>   and a small highlight, and a pale-gold ring that passes behind the planet at the top and in
>   front of it at the bottom.
> - A smaller blue planet in the bottom-left corner (center around (42,152), radius about 19)
>   with a soft dark shadow crescent along one edge, a few small darker craters and a light
>   highlight.
> - Nothing overlaps by accident: keep clear space between the rocket, its fins and both planets,
>   and keep every object fully inside the canvas (nothing touches or is cut off by the edges).

The Critic gets the same subject **plus a reference layout** (`LAYOUT` in `prompts.py`). The
layout gives the exact pixel range of every part: for example the rocket body spans x 88-112
and y 70-140, and there is about a 9 px gap between the left fin and the blue planet. The
Painter does **not** see this layout. It places the objects freely, and the Critic measures
the drawing against the layout and gives exact corrections. Spacing is therefore reached step
by step through the Critic's feedback, which makes the improvement across rounds real and
traceable in the log.

---

## Design

### Pattern: generator-critic loop (evaluator-optimizer)

```mermaid
flowchart LR
    U([Subject prompt]) --> L
    subgraph L [LoopAgent, max_iterations = 30]
        direction LR
        P["Painter (LlmAgent)<br/>7 drawing tools"] -->|canvas image| C["Critic (LlmAgent)<br/>exit_loop tool"]
        C -->|"critique in session state"| P
    end
    C -->|"exit_loop (score at least 8, round 5 or later)"| E([final.png, progress.gif, log])
```

One task produces an artifact and the other evaluates it, so a **generator-critic loop** is
the natural pattern. The roles are strictly separated:

| Agent | Role | Tools | Sees |
|---|---|---|---|
| **Painter** (`LlmAgent`) | draws and refines the picture | `fill_background`, `draw_rectangle`, `draw_ellipse`, `draw_line`, `draw_polygon`, `draw_arc`, `draw_scattered_dots` | the subject, its previous drawing steps, the Critic's feedback, and the canvas image before every step |
| **Critic** (`LlmAgent`) | judges the image, gives feedback, decides when to stop | `exit_loop` (ADK built-in) | only images: the current canvas (clean, with a coordinate grid, and 4 zoomed quarters) and the previous best version |

**Why `LoopAgent`:** a round is exactly "run the Painter, then run the Critic", repeated. That
is what `LoopAgent(sub_agents=[painter, critic], max_iterations=30)` does. `main.py` calls
`runner.run_async(...)` **once**, and ADK drives every round. There is no Python loop around
the agents. ADK 2.14.1 prints a deprecation warning for `LoopAgent`, which the assignment
allows; `main.py` hides that warning so it does not clutter the log.

**How the agents communicate:** through ADK session state, with `output_key` and placeholders
in the instructions such as `{feedback_for_painter?}`, `{previous_steps?}` and `{round?}`.
Both agents use `include_contents="none"`. Instead of an ever-growing chat history, each one
gets exactly the context it needs for the current round. This keeps the context small over
30 rounds and keeps the roles clean.

### Tools: why these seven

The assignment requires at least three tools that draw on the canvas. The Painter has seven,
and **each one draws many pixels at once**, so progress is visible in every round:

| Tool | Why |
|---|---|
| `fill_background(color)` | sets the sky; it also clears the canvas for a clean redraw |
| `draw_rectangle(x, y, width, height, color, filled)` | rocket body, stripe, shading |
| `draw_ellipse(cx, cy, rx, ry, color, filled)` | planets, window, nebulae, the ring outline |
| `draw_line(x1, y1, x2, y2, color, thickness)` | details and outlines |
| `draw_polygon(points, color, filled)` | nose cone, fins, nozzle, flame (any custom shape) |
| `draw_arc(cx, cy, rx, ry, start, end, color, thickness)` | the front half of the ring, shadow crescents, curved planet bands |
| `draw_scattered_dots(x, y, w, h, count, color, size, seed)` | a whole star field in one call |

The tools are plain Python functions, which ADK turns into tools from their type hints and
docstrings. They never raise exceptions: a wrong color or bad points return
`{"status": "error", "message": ...}`, so the model can read the message and correct its
call. Colors accept names, hex (`#ff8800`) or `rgb(...)`.

### Callbacks: how the agents see, and how the rounds are managed

All of this uses ADK's callback hooks (`callbacks.py`):

| Callback | Agent | What it does |
|---|---|---|
| `show_canvas_to_model` (before_model) | Painter | Before **every** model call, it adds the current canvas as image parts (`google.genai.types.Part` with `inline_data`; LiteLLM converts them to the OpenAI vision format): a clean view at 3x and a view with a dotted magenta coordinate grid. The Painter sees the result of each step, so it never guesses where pixels are. |
| `show_canvas_to_critic` (before_model) | Critic | Rebuilds the Critic's input from **images only**: the previous best version, the current version (clean and with the grid), and 4 zoomed close-ups (4x) of the canvas quarters, so that small parts are not overlooked. |
| `start_round` (before_agent) | Painter | Counts rounds. It gives the Painter its previous drawing steps and the feedback. If the last round scored lower than the best one, it restores the best version and tells the Painter that its last attempt was discarded. |
| `save_round_image` (after_agent) | Painter | Saves `round_XXX.png` and records the round's drawing steps. It also detects a round that repeated the previous steps exactly and warns the Painter in the next round. |
| `record_score` (after_agent) | Critic | Reads `SCORE: x/10` and remembers the best version (its steps, image and critique). |
| `ensure_exit_call` (after_model) | Critic | If the Critic writes `DECISION: STOP` but the model forgets to emit the actual tool call (this happened on the Bedrock endpoint), it adds the `exit_loop` call the Critic asked for. The decision is still the Critic's own. |
| `block_early_exit` (before_tool) | Critic | Refuses `exit_loop` before round 5, so there are always enough rounds to show progress. |

### Two key ideas behind the quality

1. **The drawing is a program, not a pile of pixels.** Every successful tool call is recorded
   with its exact arguments. Each round, the Painter receives this program, clears the canvas
   and redraws the whole scene with only the steps the Critic asked for changed. Fixes are
   clean, with no leftover fragments. The first version patched mistakes with
   background-colored rectangles, and the picture got worse every round (see run 1 below).
2. **The best version is never lost.** If a round scores lower than the best one, the next
   round continues from the best version. `final.png` is always the best-scoring drawing,
   while every round's image is still saved so the real process stays visible.

### The Critic's output format

The Critic answers in a fixed structure:

```
CHECKLIST:            one line per element: OK / FIX / MISSING + note
                      (background, rocket parts, flame, Saturn, blue planet, layout, composition)
COMPARISON WITH PREVIOUS BEST: better / same / worse, and why
SCORE: x/10           strict rubric: 10 only if there is no FIX item; a visible mistake caps it at 7
WHAT WORKS WELL:      2-4 points
WHAT SHOULD CHANGE:   the 2-4 most important problems
SUGGESTIONS FOR NEXT ROUND:  2-4 concrete instructions with coordinates, sizes and colors
DECISION: STOP / CONTINUE
```

It stops only with a score of 8 or more, all checklist items OK (at most one small FIX), and
no major problem left.

### Robustness

- Every model call has a 180 s timeout and up to 3 automatic retries (`config.py`).
- If the run still fails, for example because the server is down, `main.py` keeps everything
  produced so far: round images, `final.png`, `progress.gif` and the log.
- The model endpoint is reached directly even when a system-wide proxy is active (`NO_PROXY`).

---

## How the assignment requirements are met

| Requirement | Where |
|---|---|
| Two ADK agents with distinct roles | `agents.py`: `create_painter()`, `create_critic()` (`LlmAgent`); instructions in `prompts.py` |
| 200x200 canvas | `canvas.py` (`CANVAS_SIZE = 200`) |
| At least 3 drawing tools that draw multiple pixels | `tools.py`: 7 tools |
| Painter and Critic receive the actual rendered image | `callbacks.py`: `show_canvas_to_model`, `show_canvas_to_critic` (image parts with `inline_data`); proof: `test_vision.py` |
| Critic gives structured, actionable feedback based on the image | `CRITIC_INSTRUCTION` (fixed format); the Critic gets only images |
| Painter receives the feedback and improves | `{feedback_for_painter?}` in `PAINTER_INSTRUCTION`; `start_round` |
| Rounds orchestrated with ADK, not manual loops | `LoopAgent` in `agents.py`; a single `run_async` call in `main.py` |
| Critic stops the process, or 30 rounds at most | `exit_loop` tool + `max_iterations=30` |
| One saved image per round | `save_round_image` → `output/round_XXX.png` |
| Full conversation log | `output/conversation_log.txt` |
| Pinned versions, key kept secret | `requirements.txt`; `.env` is git-ignored; `.env.example` |

---

## Results of the final run

| Round | Score | What the Critic asked for, and what changed |
|---|---|---|
| 1 | 7/10 | Fins and stripe merged into one red block; fins too wide (reaching about x=65 and x=135), leaving too little gap to the blue planet |
| 2 | 7/10 | The fins became separate triangles; the stripe became its own band |
| 3 | 7/10 | The nebula was measured as about 90x60 px and too far left (allowed: at most 60x40) |
| 4 | 7/10 | Nebula and details adjusted, but the nebula was still too large |
| 5 | **9/10** | Nebula smaller and moved; layout OK; the Critic stopped the loop with `exit_loop` |

Each round's image is different, and every change can be traced in `conversation_log.txt` to
a concrete Critic suggestion with coordinates. The run took about 4 minutes, with 23-24
drawing steps per round.

---

## Observations

The final system is the result of ten runs. Each run exposed a problem, and each fix is part
of the final design. The images and logs of these runs are kept in `runs/`.

| Run | Problem seen | Fix |
|---|---|---|
| 1 `run1_patching` | The Painter corrected mistakes by painting background-colored rectangles over them and redrawing. Leftover fragments piled up (cut planets, several rings), so **round 1 was the best** and the picture got worse for 30 rounds. | The drawing became a **program**: tool calls are recorded and the Painter redraws the full scene each round. |
| 2 `run2_best_version` | Clean redraws, 3 rounds, scores 6 → 8 → 10. But Saturn's bands were straight lines sticking out of the planet, and the Critic still gave 10/10. | Stricter Critic: a per-element checklist, "10 only if nothing to fix", and comparison with the previous best image. |
| 3 `run3_grid_confusion` | Rounds 2-4 were **byte-identical**. The Critic kept saying "the nozzle is missing": the grey grid line at y=150 ran exactly through the grey nozzle, so the model took the nozzle for the grid. | The grid became **dotted magenta**, and the models also get a clean view without a grid. |
| 4 `run4_critic_echo` | Still "nozzle missing", although it was clearly drawn (see the zoom below). The Critic read its own previous critique and repeated it. A 16x7 px grey rectangle was also too small for the model's eye. A test with a bigger, bell-shaped nozzle was recognized at once. | The Critic no longer sees its old critique; it gets **4 zoomed quarters**; the subject asks for a bigger nozzle; small parts must be at least about 12-15 px. |
| 5 `run5_no_exit_call` | After switching to the Bedrock endpoint (the Lehmus server timed out after 9 minutes), the Critic wrote "DECISION: STOP" from round 5 on but **never emitted the tool call**, so the loop went on with identical images. | `ensure_exit_call`: a written STOP is turned into the real `exit_loop` call. |
| 6 `run6_biased_critic` | The Critic gave a weak round-1 drawing 10/10. **The same image** in `test_critic.py` got 6/10 with accurate criticism. The difference: in the loop, the Critic could read the Painter's summary ("the drawing is perfect"). | The Critic sees **only images**, never the Painter's text. |
| 7 `run7_good` | Clear progress (6 → 7 → 9), but the nebulae were big blurry blobs and the flame touched the bottom edge. | More precise subject: subtle nebulae, flame ending at y=185, shadow crescents drawn with arcs. |
| 8 `run8_refined` | Cleaner, but objects were spaced differently from the reference. | A layout table with exact positions and gaps. |
| 9 `run9_layout` | With the exact layout in the Painter's prompt, round 1 was already almost perfect, so there was **little visible improvement**. | The layout was given **only to the Critic**. |
| 10 (final, `output/`) | Every round different; the Critic measures the layout and the Painter applies the corrections; 7 → 9. | (final version) |

![Run 1: patching made the drawing worse over 30 rounds](docs/run1_patching_rounds.png)

*Run 1, rounds 1, 5, 10, 15, 21 and 26: patching over mistakes piles up fragments.*

<img src="docs/run4_identical_rounds.png" width="560" alt="Run 4: round 1 and round 4 are identical"> <img src="docs/run4_nozzle_zoom.png" width="240" alt="Zoom on the nozzle that the Critic said was missing">

*Run 4: the rounds did not change; the zoom shows the grey nozzle that the Critic kept calling "missing".*

### What went well

- **Vision works.** `test_vision.py` shows that the model correctly names shapes, colors and
  approximate coordinates it was never told about. The Critic's comparisons with the previous
  best image were accurate: it noticed reliably when a round had not changed.
- **Redrawing from a recorded program** removed all leftover artifacts at once. This was the
  single biggest quality improvement.
- **Measured feedback works.** When the Critic gives exact coordinates (for example "fins
  from (88,112) to (70,146)"), the Painter applies them precisely in the next round.
- On the Bedrock endpoint a round takes about 40-50 s, so a full run finishes in minutes.

### What went wrong, and limitations

- **The model's eye misses small details.** A few-pixel part such as a 16x7 px nozzle can be
  "invisible" to the model even though it is clearly there. Zoomed views and bigger parts
  helped, but small details are still the weakest point.
- **An LLM judge is easily biased.** Its own earlier critique and the Painter's self-praise
  both changed its scores. Giving the Critic only images made it much more reliable.
- **Scores vary between runs.** The same drawing can get 7 or 9 in different runs. The
  minimum of 5 rounds and the best-version tracking make the result stable anyway.
- **Precision versus visible progress.** The more exact the Painter's instructions, the better
  round 1 becomes and the less there is left to improve. Keeping the exact layout with the
  Critic was the balance between a clean result and visible iteration.
- **Tool calling differs between servers.** The same model called `exit_loop` correctly on
  Lehmus but only wrote it as text on Bedrock, which is why the safety net exists.
- Remaining visual flaws in the final image: the nozzle is drawn as a plain rectangle instead
  of a bell shape, the flame is fairly small, and Saturn's highlight sits near its center.

---

## Extra (not part of the assignment): any subject and a Streamlit app

This part is **optional** and was added after the assignment solution was finished. It does not
change `main.py`, `prompts.py`, `agents.py`, `requirements.txt` or the results in `output/`.

**`freestyle.py`** runs the same Painter-Critic system for **any subject you type**:

```bash
python freestyle.py "a lighthouse on a rocky island at night, with a beam of light over the sea"
```

- Same: the 7 drawing tools, all callbacks (vision, best version, minimum 5 rounds, `exit_loop`),
  `LoopAgent` orchestration and the model settings.
- Different: general instructions. The Painter gets the user's subject instead of the rocket.
  The Critic has no rocket checklist and no reference layout: it first finds the 3-7 main
  elements of the subject itself and builds its checklist from them.
- Also different: its Critic may stop early when the drawing stops improving (3 rounds in a row
  not better than the best version, best score at least 7). The best version is kept anyway.
- Results go to `studio_output/<date_time>/` (git-ignored), never to `output/`.

**`app.py`** is a Streamlit interface on top of `freestyle.py`. You type a subject (or pick an
example), choose the maximum number of rounds, and watch:

- the **live canvas** ("painting now"), updated after every drawing step of the Painter, next to
  the **best version so far**; rounds that were not better are marked as discarded,
- the Critic's full critique and a **chart of the scores** per round,
- every round's image with the Painter's summary and the Critic's feedback,
- the final drawing and the progress GIF, with downloads (PNG, GIF, or a ZIP with all files).

```bash
pip install -r requirements-app.txt     # the pinned packages + streamlit 1.68.0 and pandas 3.1.2
streamlit run app.py
```

**Live demo:** <https://multimodal-art-agents.streamlit.app>, deployed on Streamlit Community Cloud from this repository:

- Entry file: `webapp/streamlit_app.py`. It only runs `app.py`. It sits in its own folder because
  Streamlit Cloud installs the `requirements.txt` next to the entry file, so `webapp/requirements.txt`
  (the root `requirements.txt` + streamlit + pandas) is used there, and the assignment's root
  `requirements.txt` stays unchanged.
- Settings: Python 3.12. The API key is stored as a Streamlit secret
  (`MODEL_PROVIDER = "bedrock"`, `AWS_BEARER_TOKEN_BEDROCK = "..."`), never in the repository. The
  Lehmus endpoint cannot be used there because it needs the university network.
- The canvas is shared, so the app paints for one visitor at a time; other visitors see a short
  "busy" message.
- Because the demo runs on a private course API key, painting can be protected with an access code
  (the optional `APP_PASSWORD` secret). The course key expires on 7 January 2027; after that the
  demo needs a new key.

Example of a free-subject run (a lighthouse on a rocky island at night, scores 7 → 6 → 7 → 8 → 6 → 9).
Rounds 2 and 5 scored lower and were discarded automatically, and the next round continued from
the best version:

![Free-subject run: lighthouse](docs/freestyle_lighthouse.png)

---

## Project structure

```
├── main.py              # entry point: one run of the LoopAgent, logging, final.png, progress.gif
├── agents.py            # Painter, Critic and the LoopAgent
├── prompts.py           # subject prompt, reference layout, agent instructions
├── tools.py             # 7 drawing tools (+ program replay)
├── callbacks.py         # vision, round management, best version, stop handling
├── canvas.py            # the 200x200 canvas (Pillow), views and zooms for the models
├── config.py            # .env loading, model endpoint, run settings
├── logger.py            # writes to the terminal and to conversation_log.txt
├── test_*.py            # tests for each part (see above)
├── freestyle.py         # EXTRA: the same system for any subject (results in studio_output/)
├── app.py               # EXTRA: Streamlit interface for freestyle.py
├── requirements-app.txt # EXTRA: requirements.txt + streamlit + pandas (local app)
├── webapp/              # EXTRA: Streamlit Cloud entry point + its requirements.txt
├── assets/              # EXTRA: the animated painter illustration used by the app
├── requirements.txt     # pinned versions
├── .env.example         # template for the API keys (.env itself is git-ignored)
├── output/              # final run: round images, final.png, progress.gif, conversation_log.txt
├── runs/                # earlier development runs (see Observations)
└── docs/                # images used in this README
```
