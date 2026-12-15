import json
import threading
import urllib.error
import urllib.request

import pytest

from atiende.bot import Bot
from atiende.server import RateLimiter, make_server


@pytest.fixture
def server(site):
    messages = []
    bot = Bot.from_config(site, notify=messages.append, offline=True)
    httpd = make_server(bot, "127.0.0.1", 0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    yield base, bot, messages
    httpd.shutdown()
    httpd.server_close()


def call(base, path, body=None, headers=None, raw=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    request = urllib.request.Request(base + path, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, dict(response.headers), response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read().decode("utf-8")


def test_ask_answers(server):
    base, _, _ = server
    status, headers, body = call(base, "/api/ask", {"question": "How long does delivery take?"})
    data = json.loads(body)
    assert status == 200 and data["answered"]
    assert data["sources"][0]["url"].startswith("https://shop.test/")
    assert headers["Content-Type"].startswith("application/json")


def test_handoff_then_contact(server):
    base, bot, messages = server
    data = json.loads(call(base, "/api/ask", {"question": "Do you take crypto?"})[2])
    assert not data["answered"] and data["handoff"]
    status, _, _ = call(base, "/api/handoff", {"id": data["handoff"], "contact": "ana@x.cl"})
    assert status == 200
    assert bot.inbox.get(data["handoff"]).contacts == ["ana@x.cl"]
    assert "ana@x.cl wants a reply" in messages[-1]


def test_bad_requests(server):
    base, _, _ = server
    assert call(base, "/api/ask", {"question": ""})[0] == 400
    assert call(base, "/api/ask", raw=b"not json")[0] == 400
    assert call(base, "/api/ask", raw=b"[1, 2]")[0] == 400
    assert call(base, "/api/ask", raw=b"x" * 9000)[0] == 413
    assert call(base, "/api/handoff", {"id": "abc", "contact": "no-at-sign"})[0] == 400
    assert call(base, "/api/handoff", {"id": "unknown", "contact": "a@b.cl"})[0] == 404
    assert call(base, "/api/nope", {})[0] == 404
    assert call(base, "/nope")[0] == 404


def test_widget_demo_and_health(server):
    base, _, _ = server
    status, headers, body = call(base, "/widget.js")
    assert status == 200 and "attachShadow" in body
    assert headers["Content-Type"].startswith("application/javascript")
    status, _, page = call(base, "/")
    assert status == 200 and "Test Shop" in page and "/widget.js" in page
    assert json.loads(call(base, "/healthz")[2]) == {"ok": True, "sections": 3}


def test_cors_follows_allowed_origins(site):
    site.allowed_origins = ["https://shop.test"]
    httpd = make_server(Bot.from_config(site, offline=True), "127.0.0.1", 0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        ok = call(base, "/healthz", headers={"Origin": "https://shop.test"})[1]
        other = call(base, "/healthz", headers={"Origin": "https://evil.test"})[1]
    finally:
        httpd.shutdown()
        httpd.server_close()
    assert ok["Access-Control-Allow-Origin"] == "https://shop.test"
    assert "Access-Control-Allow-Origin" not in other


def test_demo_page_escapes_the_name(site):
    site.name = '<script>alert("x")</script>'
    httpd = make_server(Bot.from_config(site, offline=True), "127.0.0.1", 0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        page = call(f"http://127.0.0.1:{httpd.server_address[1]}", "/")[2]
    finally:
        httpd.shutdown()
        httpd.server_close()
    assert '<script>alert("x")' not in page and "&lt;script&gt;" in page


def test_rate_limiter():
    limiter = RateLimiter(2)
    assert limiter.allow("a") and limiter.allow("a") and not limiter.allow("a")
    assert limiter.allow("b")
    assert all(RateLimiter(0).allow("a") for _ in range(100))
