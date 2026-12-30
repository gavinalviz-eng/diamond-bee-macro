"""Recording a walk: which keys went down and up, and when."""
import threading
import time

from .core import ROUTE_KEYS


def tidy(events, speed, end):
    """Trim the wait at the start and lift anything still held at the end."""
    if not events:
        return None
    first = events[0][0]
    out = [[round(t - first, 4), k, d] for t, k, d in events]
    seconds = round(max(end - first, out[-1][0]), 4)
    held = set()
    for _, k, d in out:
        (held.add if d else held.discard)(k)
    out += [[seconds, k, False] for k in sorted(held)]
    return {"events": out, "speed": speed, "seconds": seconds}


class Recorder:
    """Watches only the movement keys, and only while Roblox is in front."""

    def __init__(self, io, is_down, keys, speed):
        self.io, self.is_down, self.speed = io, is_down, speed
        self.codes = {k: keys[k][1] for k in ROUTE_KEYS}
        self.events, self._stop = [], threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self._t0 = time.perf_counter()
        self._thread.start()

    def _run(self):
        # Keys already held when recording starts are ignored until released.
        state = {k: self.is_down(c) for k, c in self.codes.items()}
        ignored = {k for k, down in state.items() if down}
        while not self._stop.is_set():
            ready = self.io.ready()
            now = time.perf_counter() - self._t0
            for k, code in self.codes.items():
                down = ready and self.is_down(code)
                if down != state[k]:
                    state[k] = down
                    if k in ignored:
                        ignored.discard(k)
                    else:
                        self.events.append([now, k, down])
            time.sleep(0.002)

    def stop(self):
        self._stop.set()
        self._thread.join(2)
        return tidy(self.events, self.speed, time.perf_counter() - self._t0)
