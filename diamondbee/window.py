"""Opens the page in its own window and ends the app when that window closes."""
import os
import subprocess
import threading
import time
import webbrowser

from . import win
from .app import Controller
from .server import Server

BROWSERS = [r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"]
QUIET = 150         # seconds without a word from the page before the app closes itself


def _browser():
    for base in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        for name in BROWSERS:
            path = os.path.join(os.environ.get(base, ""), name)
            if os.path.isabs(path) and os.path.isfile(path):
                return path
    return None


def open_page(url, profile):
    """A window with no tabs or address bar, or a normal browser tab without Edge or Chrome."""
    path = _browser()
    if path:
        try:
            return subprocess.Popen([
                path, "--app=" + url, "--user-data-dir=" + profile, "--window-size=980,760",
                "--no-first-run", "--no-default-browser-check", "--disable-background-mode",
                "--disable-sync", "--disable-extensions",
                # Keep the page live while Roblox covers it.
                "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                "--disable-backgrounding-occluded-windows"])
        except OSError:
            pass
    webbrowser.open(url)
    return None


def main(folder):
    win.setup()
    lock = win.single_instance()
    if lock is None:
        win.user32.MessageBoxW(None, "Diamond Bee is already open.", "Diamond Bee Macro", 0x40)
        return
    app = Controller(folder)
    server = Server(app)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        browser = open_page(server.url, os.path.join(os.path.abspath(folder), "browser"))
        opened = time.monotonic()
        while True:
            time.sleep(0.25)
            now = time.monotonic()
            quiet = now - server.last_seen
            closed = browser is not None and browser.poll() is not None
            # The browser may hand over to another process, so also wait for silence.
            if closed and quiet > 3 and now - opened > 15 or quiet > QUIET:
                break
    finally:
        server.shutdown()
        app.close()
