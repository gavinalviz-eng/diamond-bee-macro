"""The app's side of detection: starts and stops the worker, keeps its newest look,
and turns boxes into targets for the engine.

The engine uses three things: `on`, `tune` (live settings) and `look(now)`. A look
that is too old, or a worker that has failed, gives None, and the engine then
releases the walk keys and carries on without detection.
"""
import multiprocessing
import os
import threading
import time
from collections import namedtuple

from .. import core, tokens, win
from . import worker

Look = namedtuple("Look", "t aspect items")     # items: (rule, x, y)
AIM = {"Center": 0.0, "Top": -0.5, "Bottom": 0.5}


def targets(found, cfg):
    """The boxes to act on, as (rule, x, y) at the chosen point of each box."""
    tune, out, table = cfg["detect"], [], tokens.rules(cfg)
    for label, confidence, x, y, _w, h in found:
        if confidence < tune["confidence"] or tune["target"] not in (core.ANY, label):
            continue
        rule = tokens.rule_for(label, table)
        if rule:
            out.append((rule, x, y + AIM[tune["point"]] * h))
    return out


class Pipeline:
    def __init__(self, cfg, model_dir, log=None, exe=win.ROBLOX_EXE):
        self.cfg, self.model_dir, self.exe = cfg, model_dir, exe
        self.log = log or (lambda text: None)
        self.lock = threading.RLock()
        self.process = self.pipe = None
        self._reset()

    def _reset(self):
        self.latest = self.picture = None
        self.labels, self.device, self.error, self.ready = [], "", "", False
        self.view_until = 0
        self.saved = None

    # ---- what the engine uses ----
    @property
    def on(self):
        return self.pipe is not None

    @property
    def tune(self):
        return self.cfg["detect"]

    def _fresh(self, now):
        """The newest look, unless it is too old to walk by."""
        look = self.latest
        limit = max(0.4, 3 / self.tune["fps"])
        return look if look and look["game"] and now - look["t"] <= limit else None

    def look(self, now):
        look = self._fresh(now) if not self.error else None
        if not look:
            return None
        return Look(look["t"], look["w"] / look["h"], targets(look["found"], self.cfg))

    # ---- switching ----
    def _options(self):
        return dict(self.tune, model_dir=self.model_dir)

    def apply(self, cfg):
        """Follow the settings: start, stop, or pass on a change."""
        with self.lock:
            self.cfg = cfg
            if not self.tune["enabled"]:
                self.stop()
            elif not self.on:
                self._start()
            else:
                self._send("options", self._options())

    def _start(self):
        self._reset()
        ctx = multiprocessing.get_context("spawn")
        ours, theirs = ctx.Pipe()
        process = ctx.Process(target=worker.run, args=(theirs, self._options(), self.exe),
                              daemon=True)
        try:
            process.start()
        except OSError as err:
            self.error = "Detection could not start: %s" % err
            ours.close()
            theirs.close()
            return
        theirs.close()
        self.process, self.pipe = process, ours
        threading.Thread(target=self._read, args=(ours,), daemon=True).start()

    def stop(self):
        with self.lock:
            pipe, process = self.pipe, self.process
            self.pipe = self.process = None     # the engine sees "off" from here on
            self._reset()
        if pipe:
            try:
                pipe.send(("stop",))
            except (OSError, ValueError):
                pass
            process.join(1.5)
            if process.is_alive():              # stuck inside a model
                process.terminate()
                process.join(1)
            pipe.close()

    def restart(self):
        self.stop()
        self.apply(self.cfg)

    def _send(self, *message):
        with self.lock:
            if self.pipe and not self.error:
                try:
                    self.pipe.send(message)
                    return True
                except (OSError, ValueError):
                    pass
        return False

    def _read(self, pipe):
        while True:
            try:
                message = pipe.recv()
            except (EOFError, OSError, TypeError):
                message = ("error", "Detection stopped unexpectedly.")
            with self.lock:
                if self.pipe is not pipe:
                    return                      # switched off, or replaced
                kind = message[0]
                if kind == "look":
                    self.latest = message[1]
                elif kind == "picture":
                    self.picture = message[1:]
                elif kind == "ready":
                    self.ready, self.labels, self.device = True, message[1], message[2]
                elif kind == "saved":
                    self.saved = message[1]
                    self.log("Training picture saved." if message[1]
                             else "No picture was saved. Is Roblox open?")
                elif kind == "error" and not self.error:
                    self.error, self.latest = message[1], None
                    self.log(message[1])
            if kind == "error":
                return

    # ---- what the window uses ----
    def view(self):
        """The newest (bmp, look), and keep them coming for a moment."""
        now = time.perf_counter()
        if self.view_until - now < 1:
            self.view_until = now + 3
            self._send("view", self.view_until)
        return self.picture

    def save_example(self, folder):
        os.makedirs(folder, exist_ok=True)
        return self._send("save", folder)

    def status(self, target=""):
        """{state, text, fps, ms, ...} for the live indicator."""
        look = self._fresh(time.perf_counter())
        out = {"on": self.on, "fps": 0, "ms": 0, "count": 0, "labels": self.labels,
               "device": self.device, "target": target}
        if self.error:
            state, text = "error", self.error
        elif not self.on:
            state, text = "off", "Off"
        elif not self.ready:
            state, text = "starting", "Starting"
        elif self.latest and not self.latest["game"]:
            state, text = "waiting", "Waiting for Roblox to open"
        elif not look:
            state, text = "stalled", "Detection stalled. Walking to targets is halted."
        else:
            hits = targets(look["found"], self.cfg)
            out.update(fps=round(look["fps"], 1), ms=round(look["ms"], 1), count=len(hits))
            if target:
                state, text = "locked", "Walking to " + target
            elif hits:
                state, text = "seeing", "%d target%s in view" % (len(hits), "s"[len(hits) == 1:])
            else:
                state, text = "looking", "Looking. No target in view"
        out.update(state=state, text=text)
        return out
