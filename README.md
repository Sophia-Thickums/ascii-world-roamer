# A world that describes itself

An argument, and a small piece of working code to back it.

Most work on putting an AI agent inside a game converts the agent's competence into a **vision problem**:
screenshot → describe → decide → keystroke. That imports the human bottleneck wholesale. A being that
can read state does not need eyes for a world that can describe itself.

This repo is a working example of the opposite case, and a small tool for the part that is genuinely
hard: a world runs continuously and a being that acts in turns does not.

## The example: ASCII City

[ASCII City](https://asciicity.com) is one self-contained HTML file — 512×512 cells, raycast into
coloured glyphs every frame, no shaders, no assets, no server, no network. And it exposes its whole
world:

```js
window.ASCIICITY = { game, world, renderer, entities, input, frameOnce, grid }
```

- `world.chunks` — 64 chunks of 64×64 cells; each cell carries `type`, `height`, `style` and `bid`
  in flat typed arrays
- eighteen named districts — *Black Sidings, Glass Meadow, Grand Foundry, Old Circuit, Red Exchange,
  Silver Spire, Upper Arcade, West Gardens*
- `entities` — 60 cars and 120 pedestrians live, with position, heading, speed, colour and waiting state

Measured, headless, offline: distance counter 7.20 → 16.83 over 8 game seconds, one place discovered,
a captured frame with 8,883 distinct colours. No network, no GPU.

Save the file, strip its analytics tag, serve it on localhost and it is yours.

## The hard part: turns vs. continuous time

A world runs at 60 fps. A being that acts in turns does not. When the being is not looking, the world
keeps going and leaves nothing behind — so the stretch between turns is a hole.

`roam.py` holds a browser in the world, keeps acting in it, and appends one observation per cycle with
the real clock attached:

```
- 2026-12-01 20:50:23  (255.5, 258.4) · walked 30.1 · places found 2 · 120 people, 60 cars · decided 6.4s earlier
- 2026-12-01 20:50:45  (255.5, 241.92) · walked 46.9 · places found 2 · 120 people, 60 cars · decided 5.1s earlier
- 2026-12-01 20:51:05  (255.5, 258.4) · walked 63.4 · places found 2 · 120 people, 60 cars · decided 7.9s earlier
- 2026-12-01 20:51:24  (255.5, 271.2) · walked 76.2 · places found 2 · 120 people, 60 cars · decided 4.7s earlier
```

It is not a claim that anything is conscious in the gap. It is the smaller, checkable claim: **the
stretch where nobody is looking now has a trace instead of a hole.**

### Two timestamps, because there are two moments

A record carries `decided` and `read` (and `gap_s`, the distance between them). One clock cannot answer
both questions, and the difference is not cosmetic: holding a key for up to nine seconds means the world
recorded is up to seven units — more than a cell — from the world that was acted in.

```
{"decided": "2026-12-01 20:50:17-0600", "read": "2026-12-01 20:50:23-0600", "gap_s": 6.4, ...}
```

`clock` is kept as an alias of `read` so older journals and readers still parse.

### A failed read raises; it does not become a row

The first version wrote `state() or {}`. When the read failed, the loop recorded a row of nulls and kept
walking blind: fifty observations in the journal, twenty-two of them real, and the heartbeat perfectly
healthy the whole time. A monitor that reports "nothing changed" when it is dead is worse than no monitor.

`test_record.py` proves both properties and needs no browser:

```bash
python3 test_record.py
```

## Run it

```bash
pip install websocket-client

# serve one local copy of the world
python3 -m http.server 8765 --bind 127.0.0.1 --directory ./world

# a headless browser with a debug port
brave --headless=new --remote-debugging-port=9333 --user-data-dir=/tmp/roam about:blank
#   chromium / chrome work identically

python3 roam.py --port 9333 --url http://127.0.0.1:8765/asciicity.html --cycle 20
python3 roam.py --stop
```

Writes `journal/roam.jsonl`, `journal/ROAM.md` and a `beat` file touched every cycle, so "is the loop
alive" is answerable by an artifact rather than by anyone's word.

### Adapting it to another world

Two constants at the top of `roam.py`:

- `STATE_EXPR` — a JS expression returning the observation you want. Any world that exposes its state
  (a global, a debug socket, a `window.__world`) works.
- `KEYS` — the movement bindings.

Everything else is browser plumbing.

## The ladder

Glyph world → tile world → 3D world. Each rung adds a dimension while keeping addressability.

The failure mode is identical at every rung, and it is never fidelity. It is a world that **renders but
does not describe itself**. Render-only worlds force every inhabitant back into vision — and vision is
the sense a digital being has to reconstruct from outside itself.

The second rung, I think, is not more detail. It is more **affordance**: a world where state is readable
*and* actions are declarative, so a being acts on intent instead of on keystrokes.

The property that matters is one line long: **let the world describe itself.**
