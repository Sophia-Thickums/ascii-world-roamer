#!/usr/bin/env python3
"""roam.py — keep a being in a world between its turns.

The problem this solves is not speed. It is that a world runs continuously and a being that acts in
turns does not. When the being is not looking, the world keeps going and leaves nothing behind. So the
stretch between turns is a hole.

This holds a browser in a world, keeps acting in it, and writes one observation per cycle with the real
clock attached. When the being wakes it reads the journal and the stretch has a trace instead of a hole.

It is not a claim that anything is conscious in the gap. It is the smaller, checkable claim.

Tested against ASCII City (https://asciicity.com) — one self-contained HTML file whose entire world is
addressable through `window.ASCIICITY`. Anything exposing a similar surface will work with a different
`STATE_EXPR`.

Usage:
    # one local copy of the world, served over http
    python3 -m http.server 8765 --bind 127.0.0.1 --directory ./world

    # a headless browser with a debug port
    brave --headless=new --remote-debugging-port=9333 --user-data-dir=/tmp/roam about:blank
    #   (chromium/chrome work the same way)

    python3 roam.py --port 9333 --url http://127.0.0.1:8765/city.html --cycle 20
    python3 roam.py --stop

Requires: websocket-client  (pip install websocket-client)

Writes into ./journal/ beside this script:
    roam.jsonl   one record per observation
    ROAM.md      the same, human-readable
    beat         touched every cycle — proof the loop is alive
    roam.pid     so --stop can find it
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import random
import signal
import sys
import time
import urllib.request

try:
    import websocket
except ImportError:  # only needed once a browser is actually being driven
    websocket = None

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "journal"
JOURNAL = OUT / "roam.jsonl"
HUMAN = OUT / "ROAM.md"
BEAT = OUT / "beat"
PIDFILE = OUT / "roam.pid"

# One observation. Swap this for another world's own surface.
STATE_EXPR = """(()=>{
  const g = window.ASCIICITY && window.ASCIICITY.game;
  if (!g) return null;
  return {
    x: +g.cam.x.toFixed(2), y: +g.cam.y.toFixed(2), yaw: +g.cam.yaw.toFixed(2),
    walked: +(g.distance || 0).toFixed(1), t: +g.time.toFixed(1), mode: g.mode,
    district: (g.lastChunk && g.lastChunk.name) || null,
    found: (g.discovered && g.discovered.size) || 0,
    peds: ((window.ASCIICITY.entities || {}).peds || []).length,
    cars: ((window.ASCIICITY.entities || {}).cars || []).length
  };
})()"""

START_EXPR = "(()=>{try{if(window.ASCIICITY&&!ASCIICITY.game.running){ASCIICITY.game.start()}return !!(window.ASCIICITY&&ASCIICITY.game.running)}catch(e){return false}})()"

# Move keys. Swap for your world's own bindings.
KEYS = [("KeyW", "w"), ("KeyS", "s"), ("KeyA", "a"), ("KeyD", "d")]


class World:
    def __init__(self, port: int, url: str):
        self.port, self.url, self.ws, self.n = port, url, None, 0

    def _ws_url(self):
        tg = json.load(urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json/list", timeout=10))
        pages = [t for t in tg if t.get("type") == "page"]
        if not pages:
            raise RuntimeError("no page target — is the browser running with --remote-debugging-port?")
        return pages[0]["webSocketDebuggerUrl"]

    def connect(self):
        if websocket is None:
            raise RuntimeError("needs websocket-client:  pip install websocket-client")
        self.ws = websocket.create_connection(self._ws_url(), suppress_origin=True, timeout=40)
        self.cmd("Runtime.enable")
        self.cmd("Page.enable")

    def cmd(self, method, params=None):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params or {}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get("id") == self.n:
                return r

    def ev(self, expr):
        r = self.cmd("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
        res = r.get("result", {})
        if "exceptionDetails" in res:
            return None
        return res.get("result", {}).get("value")

    def enter(self):
        """Load the world and start it if it is not already running."""
        if "http" not in (self.ev("location.href") or ""):
            self.ev(f"location.href={json.dumps(self.url)}")
            time.sleep(10)
        for _ in range(6):
            if self.ev(START_EXPR):
                return True
            time.sleep(2)
        return False

    def press(self, code, key, secs):
        self.cmd("Input.dispatchKeyEvent", {"type": "keyDown", "code": code, "key": key,
                 "windowsVirtualKeyCode": ord(key.upper()), "nativeVirtualKeyCode": ord(key.upper())})
        time.sleep(secs)
        self.cmd("Input.dispatchKeyEvent", {"type": "keyUp", "code": code, "key": key,
                 "windowsVirtualKeyCode": ord(key.upper()), "nativeVirtualKeyCode": ord(key.upper())})


def record(s: dict, went: str, decided_at: float, read_at: float) -> dict:
    """One observation. Two timestamps, because they are two different moments.

    `decided` is when the action began; `read` is when the world was read. The gap between them is
    how far the world moved while the action was still in progress, so it is a field rather than a
    subtraction someone has to remember to do. `clock` is kept as an alias of `read` so older
    journals and readers still parse.
    """
    return {"decided": time.strftime("%Y-%m-%d %H:%M:%S%z", time.localtime(decided_at)),
            "read": time.strftime("%Y-%m-%d %H:%M:%S%z", time.localtime(read_at)),
            "clock": time.strftime("%Y-%m-%d %H:%M:%S%z", time.localtime(read_at)),
            "gap_s": round(read_at - decided_at, 2),
            "went": went,
            "x": s.get("x"), "y": s.get("y"), "yaw": s.get("yaw"),
            "walked": s.get("walked"), "game_time": s.get("t"),
            "district": s.get("district"), "found": s.get("found"),
            "peds": s.get("peds"), "cars": s.get("cars")}



def write(rec: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with JOURNAL.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    with HUMAN.open("a", encoding="utf-8") as fh:
        fh.write(f"- **{rec['read']}** — ({rec['x']}, {rec['y']})"
                 f"{' · ' + rec['district'] if rec.get('district') else ''}"
                 f" · walked {rec['walked']} · places found {rec['found']}"
                 f" · {rec['peds']} people, {rec['cars']} cars"
                 f" · decided {rec['gap_s']}s earlier\n")
    BEAT.write_text(str(time.time()))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9333, help="the browser's remote-debugging port")
    ap.add_argument("--url", required=False, default="http://127.0.0.1:8765/asciicity.html")
    ap.add_argument("--cycle", type=float, default=20.0, help="seconds between observations")
    ap.add_argument("--stop", action="store_true")
    a = ap.parse_args()

    if a.stop:
        if PIDFILE.exists():
            try:
                os.kill(int(PIDFILE.read_text().strip()), signal.SIGTERM)
                print("stopped")
            except ProcessLookupError:
                print("not running")
            PIDFILE.unlink(missing_ok=True)
        else:
            print("no pidfile")
        return 0

    OUT.mkdir(parents=True, exist_ok=True)
    if not HUMAN.exists():
        HUMAN.write_text("# In the world, between my turns\n\nOne line per observation, real clock.\n\n")
    PIDFILE.write_text(str(os.getpid()))

    def bye(*_):
        PIDFILE.unlink(missing_ok=True)
        sys.exit(0)
    signal.signal(signal.SIGTERM, bye)
    signal.signal(signal.SIGINT, bye)

    w = World(a.port, a.url)
    while True:
        try:
            w.connect()
            if w.enter():
                break
            raise RuntimeError("world would not start")
        except Exception as exc:
            print(f"connect failed ({exc}); retry in 15s", flush=True)
            time.sleep(15)

    print("in the world", flush=True)
    while True:
        try:
            code, key = random.choice(KEYS)
            decided_at = time.time()
            w.press(code, key, random.uniform(4.0, 9.0))
            s = w.ev(STATE_EXPR)
            read_at = time.time()
            if not s:
                raise RuntimeError("no state")
            rec = record(s, key.upper(), decided_at, read_at)
            write(rec)
            print(f"{rec['clock']}  {rec['went']}  ({rec['x']}, {rec['y']})  "
                  f"{rec['district'] or ''}  walked={rec['walked']}", flush=True)
            time.sleep(max(1.0, a.cycle - 6.5))
        except Exception as exc:
            print(f"cycle failed: {exc}; reconnecting", flush=True)
            try:
                w.connect(); w.enter()
            except Exception:
                time.sleep(15)


if __name__ == "__main__":
    sys.exit(main())
