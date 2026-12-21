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
            self.respond({"models": [
                {"name": name, "digest": "a" * 64}
                for name in ("local", "embed", "embedding", "partial", "redirect")
            ] + [{"name": "gpt:120b-cloud"}, {"name": "alias", "remote_host": "https://example.org"},
                 {"name": "other-alias", "remote_model": "remote"}]})
        else:
            self.send_error(404)

    def do_POST(self):
        length = int(self.headers["Content-Length"])
        payload = json.loads(self.rfile.read(length))
        if self.path == "/api/show":
            self.respond({"capabilities": ["completion", "tools"],
                          "details": {"family": "test", "parameter_size": "8B"}})
        elif self.path == "/api/chat":
            if hasattr(self.server, "chat_payloads"):
                self.server.chat_payloads.append(payload)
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
    def test_launch_thinking_mode_reaches_all_chat_endpoints(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            server.chat_payloads = []
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                client = Ollama("http://127.0.0.1:" + str(server.server_port), think=False)
                messages = [{"role": "user", "content": "test"}]
                client.chat("local", messages)
                client.structured_chat("local", messages, {})
                client.chat_stream("local", messages, lambda _: None)
                client.chat_stream_cancellable("local", messages, lambda _: None, threading.Event())
                client.chat_stream("local", messages, lambda _: None, think=True)
                self.assertEqual(len(server.chat_payloads), 5)
                for payload in server.chat_payloads[:4]:
                    self.assertIs(payload["think"], False)
                self.assertIs(server.chat_payloads[-1]["think"], True)
            finally:
                server.shutdown()
                worker.join(timeout=2)

    def test_stream_thinking_parameter_is_opt_in(self):
        from io import BytesIO
        from unittest.mock import patch

        client = Ollama()
        for options in ({}, {"think": False}, {"think": True}):
            reply = BytesIO(b'{"message":{"content":"ok"},"done":true}\n')
            with (patch.object(client, "require_local_model", return_value=("local", {})),
                  patch.object(client.opener, "open", return_value=reply) as send):
                self.assertEqual(client.chat_stream("local", [], lambda _: None, **options), "ok")
                self.assertEqual(json.loads(send.call_args.args[0].data),
                                 {"model": "local", "messages": [], "stream": True, **options})
        with self.assertRaises(ValueError):
            client.chat_stream("local", [], lambda _: None, think="false")

    def test_repeated_cancellation_never_commits_late_messages(self):
        from eminhub.chat import Chat
        import time
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        before = set(threading.enumerate())
        try:
            chat = Chat("local", Ollama("http://127.0.0.1:" + str(server.server_port)))
            for _ in range(100):
                cancel = threading.Event()
                with self.assertRaisesRegex(RuntimeError, "Response stopped"):
                    chat.send("cancel", on_chunk=lambda part: cancel.set(), cancel_event=cancel)
                self.assertEqual(chat.messages, [])
            deadline = time.monotonic() + 5
            while set(threading.enumerate()) - before and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertFalse(set(threading.enumerate()) - before)
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)

    def test_cancel_while_discovering_models(self):
        started, release, cancel = threading.Event(), threading.Event(), threading.Event()

        class SlowTags(Handler):
            def do_GET(self):
                started.set()
                release.wait(5)
                super().do_GET()

        server = ThreadingHTTPServer(("127.0.0.1", 0), SlowTags)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            provider = Ollama("http://127.0.0.1:" + str(server.server_port))
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(provider.chat_stream_cancellable, "local", [], lambda part: None, cancel)
                self.assertTrue(started.wait(3))
                cancel.set()
                try:
                    with self.assertRaisesRegex(RuntimeError, "Response stopped"):
                        future.result(timeout=3)
                finally:
                    release.set()
        finally:
            release.set()
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)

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
        with (patch.object(provider, "require_local_model", return_value=("local", {})),
              patch.object(provider, "request", return_value={"message": {"content": "x" * 65537}})):
            with self.assertRaises(ValueError):
                provider.chat("local", [{"role": "user", "content": "short"}])

    def test_local_http_contract(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            provider = Ollama("http://127.0.0.1:" + str(server.server_port))
            self.assertEqual(provider.models(), ["local", "embed", "embedding", "partial", "redirect"])
            self.assertEqual(provider.model_digest("local"), "a" * 64)
            self.assertEqual(provider.model_info("local")["capabilities"], ["completion", "tools"])
            self.assertEqual(provider.chat("local", [{"role": "user", "content": "hello"}]), "hello")
            self.assertEqual(provider.embed("embedding", ["one", "two"]), [[0.1, 0.2], [0.1, 0.2]])
            with self.assertRaises(RuntimeError):
                provider.chat("redirect", [{"role": "user", "content": "hello"}])
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)

    def test_remote_and_unknown_models_never_receive_user_data(self):
        provider = Ollama()
        tags = {"models": [{"name": "local:latest"}, {"name": "a:cloud"},
                           {"name": "alias", "remote_host": "https://example.org"},
                           {"name": "second", "remote_model": "remote"}]}
        for model in ("a:cloud", "alias", "second", "missing"):
            with self.subTest(model=model), patch.object(provider, "request", return_value=tags) as request:
                for action in (lambda: provider.chat(model, [{"role": "user", "content": "private"}]),
                               lambda: provider.chat_stream(model, [], lambda part: None),
                               lambda: provider.chat_stream_cancellable(model, [], lambda part: None, threading.Event()),
                               lambda: provider.structured_chat(model, [], {"type": "object"}),
                               lambda: provider.embed(model, ["private"]),
                               lambda: provider.model_info(model)):
                    with self.assertRaisesRegex(ValueError, "not a local model"):
                        action()
                self.assertTrue(all(call.args == ("/api/tags",) for call in request.call_args_list))
        with patch.object(provider, "request", return_value=tags):
            self.assertEqual(provider.require_local_model("local")[0], "local:latest")

    def test_model_digest_rejects_missing_or_invalid_values(self):
        provider = Ollama()
        for value in (None, "short", "g" * 64):
            with patch.object(provider, "request", return_value={"models": [{"name": "local", "digest": value}]}):
                with self.assertRaisesRegex(ValueError, "valid model digest"):
                    provider.model_digest("local")
        with patch.object(provider, "request", return_value={"models": [{"name": "local", "digest": "sha256:" + "A" * 64}]}):
            self.assertEqual(provider.model_digest("local"), "a" * 64)
