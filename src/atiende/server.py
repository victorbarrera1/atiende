"""HTTP server: the JSON API, the embeddable widget and a demo page. Standard library only."""

from __future__ import annotations

import json
import threading
import time
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from urllib.parse import urlparse

from .bot import Bot

MAX_BODY = 8 * 1024


class RateLimiter:
    """At most `limit` questions per client per minute. 0 turns it off."""

    def __init__(self, limit: int, window: float = 60.0):
        self.limit, self.window = limit, window
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, client: str) -> bool:
        if self.limit <= 0:
            return True
        now = time.monotonic()
        with self._lock:
            hits = self._hits[client]
            while hits and now - hits[0] > self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            return True


def _static(name: str) -> str:
    return resources.files("atiende").joinpath("static", name).read_text(encoding="utf-8")


def make_handler(bot: Bot):
    config = bot.config
    limiter = RateLimiter(config.rate_limit)
    widget = _static("widget.js")
    demo = _static("demo.html")
    lang = config.language if config.language in ("en", "es") else "en"

    class Handler(BaseHTTPRequestHandler):
        server_version = "atiende"
        sys_version = ""

        def log_message(self, format: str, *args) -> None:  # noqa: A002 - signature from the stdlib
            pass

        def _cors(self) -> None:
            origin = self.headers.get("Origin")
            allowed = config.allowed_origins
            if origin and ("*" in allowed or origin in allowed):
                self.send_header("Access-Control-Allow-Origin", "*" if "*" in allowed else origin)
                self.send_header("Vary", "Origin")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")

        def _send(self, status: int, body: str | bytes, kind: str) -> None:
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self._cors()
            self.end_headers()
            self.wfile.write(data)

        def _json(self, status: int, payload: dict) -> None:
            self._send(status, json.dumps(payload, ensure_ascii=False), "application/json; charset=utf-8")

        def do_OPTIONS(self) -> None:  # noqa: N802
            self.send_response(204)
            self._cors()
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path == "/widget.js":
                self._send(200, widget, "application/javascript; charset=utf-8")
            elif path == "/healthz":
                self._json(200, {"ok": True, "sections": len(bot.index.chunks)})
            elif path == "/":
                host = self.headers.get("Host", "localhost")
                page = demo.replace("{name}", _escape(config.name)).replace("{lang}", lang)
                self._send(
                    200, page.replace("{origin}", _escape(f"http://{host}")), "text/html; charset=utf-8"
                )
            else:
                self._json(404, {"error": "not found"})

        def _body(self) -> dict | None:
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = -1
            if length < 0 or length > MAX_BODY:
                self._json(413, {"error": "request too large"})
                return None
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._json(400, {"error": "send JSON"})
                return None
            if not isinstance(data, dict):
                self._json(400, {"error": "send a JSON object"})
                return None
            return data

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path not in ("/api/ask", "/api/handoff"):
                self._json(404, {"error": "not found"})
                return
            if not limiter.allow(self.client_address[0]):
                self._json(429, {"error": "too many questions, try again in a minute"})
                return
            data = self._body()
            if data is None:
                return
            if path == "/api/ask":
                question = data.get("question")
                if not isinstance(question, str) or not question.strip():
                    self._json(400, {"error": "question is required"})
                    return
                self._json(200, bot.ask(question).to_dict())
                return
            gap_id, contact = data.get("id"), data.get("contact")
            if not isinstance(gap_id, str) or not isinstance(contact, str) or "@" not in contact:
                self._json(400, {"error": "id and a contact email are required"})
                return
            gap = bot.inbox.add_contact(gap_id, contact) if bot.inbox else None
            if not gap:
                self._json(404, {"error": "unknown handoff"})
                return
            if bot.notify:
                bot.notify(f"atiende: {contact.strip()} wants a reply to:\n> {gap.question}")
            self._json(200, {"ok": True})

    return Handler


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def make_server(bot: Bot, host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), make_handler(bot))
    server.daemon_threads = True
    return server
