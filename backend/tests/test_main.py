"""バックエンド API の簡易テスト（標準ライブラリの unittest だけで動く）。

実行方法（backend/ で）:
    uv run python -m unittest discover -s tests
"""

import asyncio
import json
import os
import sys
import tempfile
import unittest

# テスト用に一時ファイルの DB を使う（本物の chat.db を汚さない）
_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_TMP_DIR.name, 'test.db')}"
os.environ.pop("CORS_ALLOW_ORIGINS", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import main  # noqa: E402


def request(method, path, body=None, headers=None):
    """ASGI アプリを直接呼び出して (status, headers, body) を返す。"""
    raw_headers = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    payload = b""
    if body is not None:
        payload = json.dumps(body).encode()
        raw_headers.append((b"content-type", b"application/json"))
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": raw_headers,
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    }
    sent = {"done": False}
    result = {"status": None, "headers": {}, "body": b""}

    async def receive():
        if not sent["done"]:
            sent["done"] = True
            return {"type": "http.request", "body": payload, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        if message["type"] == "http.response.start":
            result["status"] = message["status"]
            result["headers"] = {k.decode().lower(): v.decode() for k, v in message["headers"]}
        elif message["type"] == "http.response.body":
            result["body"] += message.get("body", b"")

    asyncio.run(main.app(scope, receive, send))
    return result["status"], result["headers"], result["body"]


def json_body(body):
    return json.loads(body.decode()) if body else None


class CorsTest(unittest.TestCase):
    def test_allowed_origin_is_reflected(self):
        _, headers, _ = request(
            "GET", "/api/sessions", headers={"Origin": "http://localhost:3000"}
        )
        self.assertEqual(headers.get("access-control-allow-origin"), "http://localhost:3000")

    def test_preflight_from_frontend_is_allowed(self):
        status, headers, _ = request(
            "OPTIONS", "/api/sessions/1/messages",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("access-control-allow-origin"), "http://localhost:3000")

    def test_unknown_origin_is_not_allowed(self):
        _, headers, _ = request(
            "GET", "/api/sessions", headers={"Origin": "https://evil.example", "Cookie": "a=b"}
        )
        self.assertNotIn("access-control-allow-origin", headers)
        self.assertNotEqual(headers.get("access-control-allow-credentials"), "true")


class SessionApiTest(unittest.TestCase):
    def setUp(self):
        # 返答の待ち時間をなくしてテストを速くする
        self._sleep = main.time.sleep
        main.time.sleep = lambda _s: None

    def tearDown(self):
        main.time.sleep = self._sleep

    def test_create_post_and_list_messages_in_order(self):
        status, _, body = request("POST", "/api/sessions", body={})
        self.assertEqual(status, 200)
        session_id = json_body(body)["id"]

        for text in ["こんにちは", "自己紹介して", "三つ目"]:
            status, _, body = request(
                "POST", f"/api/sessions/{session_id}/messages",
                body={"role": "user", "content": text},
            )
            self.assertEqual(status, 200)
            self.assertEqual(json_body(body)["role"], "model")

        status, _, body = request("GET", f"/api/sessions/{session_id}/messages")
        self.assertEqual(status, 200)
        messages = json_body(body)
        self.assertEqual(len(messages), 6)
        ids = [m["id"] for m in messages]
        self.assertEqual(ids, sorted(ids))
        self.assertEqual([m["role"] for m in messages], ["user", "model"] * 3)

        # 最初のメッセージからタイトルが付く
        _, _, body = request("GET", "/api/sessions")
        titles = {s["id"]: s["title"] for s in json_body(body)}
        self.assertEqual(titles[session_id], "こんにちは")

    def test_empty_message_is_rejected(self):
        _, _, body = request("POST", "/api/sessions", body={})
        session_id = json_body(body)["id"]
        status, _, _ = request(
            "POST", f"/api/sessions/{session_id}/messages",
            body={"role": "user", "content": ""},
        )
        self.assertEqual(status, 422)

    def test_unknown_session_returns_404(self):
        status, _, _ = request("GET", "/api/sessions/999999/messages")
        self.assertEqual(status, 404)
        status, _, _ = request("DELETE", "/api/sessions/999999")
        self.assertEqual(status, 404)

    def test_delete_session(self):
        _, _, body = request("POST", "/api/sessions", body={"title": "消す"})
        session_id = json_body(body)["id"]
        status, _, _ = request("DELETE", f"/api/sessions/{session_id}")
        self.assertEqual(status, 200)
        status, _, _ = request("GET", f"/api/sessions/{session_id}/messages")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
