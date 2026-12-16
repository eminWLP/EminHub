from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest.mock import patch

from eminhub.ollama import Ollama


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/tags":
            self.respond({"models": [{"name": "local"}]})
        else:
            self.send_error(404)

    def do_POST(self):
        length = int(self.headers["Content-Length"])
        payload = json.loads(self.rfile.read(length))
        if self.path == "/api/show":
            self.respond({"capabilities": ["completion", "tools"],
                          "details": {"family": "test", "parameter_size": "8B"}})
        elif self.path == "/api/chat":
            if payload.get("stream"):
                raw = b'{"message":{"content":"hel"},"done":false}\n{"message":{"content":"lo"},"done":true}\n'
                if payload.get("model") == "partial":
                    raw = b'{"message":{"content":"hel"},"done":false}\n'
                self.send_response(200)
                self.end_headers()
                self.wfile.write(raw)
                return
            if payload.get("model") == "redirect":
                self.send_response(302)
                self.send_header("Location", "https://example.org/")
                self.end_headers()
                return
            if isinstance(payload.get("format"), dict):
                schema = payload["format"]
                content = ('{"steps":[{"tool":"read_file","argument":"sample.txt"}]}'
                           if "steps" in schema.get("properties", {}) else '{"ready":true}')
                self.respond({"message": {"content": content}})
                return
            self.respond({"message": {"content": payload["messages"][-1]["content"]}})
        elif self.path == "/api/embed":
            self.respond({"embeddings": [[0.1, 0.2] for _ in payload["input"]]})
        else:
            self.send_error(404)

    def respond(self, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class OllamaHttpTests(unittest.TestCase):
    def test_cancel_before_first_token(self):
        started, release, cancel = threading.Event(), threading.Event(), threading.Event()
        class SlowHandler(Handler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(200)
                self.end_headers()
                self.wfile.flush()
                started.set()
                release.wait(5)

        server = ThreadingHTTPServer(("127.0.0.1", 0), SlowHandler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            from eminhub.chat import Chat
            chat = Chat("local", Ollama("http://127.0.0.1:" + str(server.server_port)))
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(chat.send, "hello", on_chunk=lambda part: None, cancel_event=cancel)
                self.assertTrue(started.wait(3))
                cancel.set()
                with self.assertRaisesRegex(RuntimeError, "Response stopped"):
                    future.result(timeout=3)
            self.assertEqual(chat.messages, [])
        finally:
            release.set()
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)

    def test_cancellable_stream_completes(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            provider = Ollama("http://127.0.0.1:" + str(server.server_port))
            parts = []
            self.assertEqual(provider.chat_stream_cancellable("local", [], parts.append, threading.Event()), "hello")
            self.assertEqual(parts, ["hel", "lo"])
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)

    def test_release_smoke_over_http(self):
        from eminhub.smoke import live_smoke
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            report = live_smoke(Ollama("http://127.0.0.1:" + str(server.server_port)), "local", "embed")
            self.assertTrue(report["ok"], report)
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)

    def test_stream_commits_only_completed_response(self):
        from eminhub.chat import Chat
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            chat = Chat("local", Ollama("http://127.0.0.1:" + str(server.server_port)))
            chunks = []
            self.assertEqual(chat.send("hi", on_chunk=chunks.append), "hello")
            self.assertEqual(chunks, ["hel", "lo"])
            def cancel(part):
                raise RuntimeError("Response stopped")
            with self.assertRaises(RuntimeError):
                chat.send("cancel", on_chunk=cancel)
            self.assertEqual(len(chat.messages), 2)
            chat.model = "partial"
            with self.assertRaises(RuntimeError):
                chat.send("again", on_chunk=chunks.append)
            self.assertEqual(len(chat.messages), 2)
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)
    def test_oversized_model_reply_is_rejected(self):
        provider = Ollama()
        with patch.object(provider, "request", return_value={"message": {"content": "x" * 65537}}):
            with self.assertRaises(ValueError):
                provider.chat("local", [{"role": "user", "content": "short"}])

    def test_local_http_contract(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            provider = Ollama("http://127.0.0.1:" + str(server.server_port))
            self.assertEqual(provider.models(), ["local"])
            self.assertEqual(provider.model_info("local")["capabilities"], ["completion", "tools"])
            self.assertEqual(provider.chat("local", [{"role": "user", "content": "hello"}]), "hello")
            self.assertEqual(provider.embed("embedding", ["one", "two"]), [[0.1, 0.2], [0.1, 0.2]])
            with self.assertRaises(RuntimeError):
                provider.chat("redirect", [{"role": "user", "content": "hello"}])
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)
