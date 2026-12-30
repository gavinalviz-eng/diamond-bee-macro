"""Serves the page to this computer only.

It listens on 127.0.0.1, so nothing else on the network can reach it. Other web
sites open in a browser are kept out by a one-time key, a check of the Host
header, and a header on every change that another site cannot add.
"""
import hmac
import json
import os
import secrets
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .app import Refused

WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml"}
POLICY = ("default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; "
          "object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
MAX_BODY = 8 * 1024 * 1024


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, app, port=0):
        super().__init__(("127.0.0.1", port), Handler)
        self.app, self.key = app, secrets.token_urlsafe(24)
        self.host = "127.0.0.1:%d" % self.server_port
        self.url = "http://%s/?key=%s" % (self.host, self.key)
        self.last_seen = time.monotonic()       # when the page last asked for anything

    def handle_error(self, request, client_address):
        pass        # a closed tab is not a fault worth a traceback


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _reply(self, code, body=b"", kind="application/json", **headers):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", POLICY)
        for name, value in headers.items():
            self.send_header(name.replace("_", "-"), value)
        self.end_headers()
        self.wfile.write(body)

    def _allowed(self):
        if self.headers.get("Host") != self.server.host:
            return False
        for part in self.headers.get("Cookie", "").split(";"):
            name, _, value = part.strip().partition("=")
            if name == "diamondbee" and hmac.compare_digest(value.encode(),
                                                            self.server.key.encode()):
                self.server.last_seen = time.monotonic()
                return True
        return False

    def do_GET(self):
        url = urlparse(self.path)
        key = parse_qs(url.query).get("key", [""])[0]
        if url.path == "/" and key and self.headers.get("Host") == self.server.host:
            if hmac.compare_digest(key.encode(), self.server.key.encode()):
                self._reply(302, Location="/", Set_Cookie="diamondbee=%s; HttpOnly; "
                            "SameSite=Strict; Path=/" % key)
                return
        if not self._allowed():
            self._reply(403, b"Open Diamond Bee from its own window.", "text/plain")
            return
        app = self.server.app
        if url.path == "/api/state":
            self._reply(200, app.state())
        elif url.path == "/api/config":
            self._reply(200, app.config())
        elif url.path == "/api/picture":
            seen = app.pipeline.view()
            if seen:
                look = {k: seen[1][k] for k in ("found", "front")}
                self._reply(200, seen[0], "image/bmp", X_Look=json.dumps(look))
            else:
                self._reply(204)
        elif url.path == "/api/preset":
            self._reply(200, app.store.preset())
        else:
            self._file("index.html" if url.path == "/" else url.path.lstrip("/"))

    def _file(self, name):
        path = os.path.realpath(os.path.join(WEB, name))
        kind = TYPES.get(os.path.splitext(path)[1])
        if not kind or not path.startswith(os.path.realpath(WEB) + os.sep) \
                or not os.path.isfile(path):
            self._reply(404, b"Not found", "text/plain")
            return
        with open(path, "rb") as fh:
            self._reply(200, fh.read(), kind)

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length", ""))
        except ValueError:
            size = -1
        if not self._allowed() or self.headers.get("X-Diamond-Bee") != "1" \
                or not 0 <= size <= MAX_BODY:
            self.close_connection = True
            self._reply(403, {"error": "Not allowed"})
            return
        app = self.server.app
        try:
            body = json.loads(self.rfile.read(size) or b"{}")
            if not isinstance(body, dict):
                raise ValueError("Bad request")
            result = self._act(app, urlparse(self.path).path, body)
            self._reply(200, {"ok": True, "result": result, "rev": app.rev})
        except (Refused, ValueError) as err:        # check() raises ValueError with a message
            self._reply(400, {"error": str(err)})
        except KeyError:
            self._reply(400, {"error": "Something was missing from the request"})
        except Exception as err:
            app.log("That did not work: %s" % err)
            self._reply(500, {"error": "That did not work: %s" % err})

    @staticmethod
    def _act(app, path, b):
        if path == "/api/set":
            return app.set_value(b["group"], b["key"], b["value"], b.get("id"))
        if path == "/api/list":
            return app.edit_list(b["list"], b["op"], b.get("id"))
        if path == "/api/import":
            return app.import_preset(b["preset"])
        actions = {
            "start": app.start, "pause": app.pause, "stop": app.stop,
            "record": lambda: app.record(b["name"]), "test": lambda: app.test_route(b["name"]),
            "test_all": app.test_all, "scan": app.scan, "join": app.join, "roll": app.roll, "honey": app.honey,
            "add_route": lambda: app.add_route(b["name"]),
            "delete_route": lambda: app.delete_route(b["name"]),
            "forget_marks": lambda: app.forget_marks(b["name"]),
            "look": app.look, "read_bee": app.read_bee,
            "plan": lambda: app.set_plan(b["key"], b["value"]),
            "level": lambda: app.set_level(b["nectar"], b["percent"]),
            "cycle": lambda: app.set_cycle(b["i"], b.get("planter", ""), b.get("field", "")),
            "gear": lambda: app.set_gear(b["kind"], b["best"]),
            "step": lambda: app.set_step(b["step"], b["done"], b.get("before") is True),
            "test_report": app.test_report,
            "save_example": app.save_example, "film": app.film, "open_training": app.open_training, "retry_detection": app.retry_detection,
            "open_models": lambda: os.startfile(app.store.model_dir)}
        name = path[len("/api/do/"):] if path.startswith("/api/do/") else ""
        if name not in actions:
            raise Refused("Unknown request")
        return actions[name]()
