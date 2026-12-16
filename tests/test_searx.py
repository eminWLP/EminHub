from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import unittest

from eminhub.searx import Searx
from eminhub.assistant import ResearchAssistant, source_labels


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if "q=project+setup" not in self.path or "format=json" not in self.path:
            self.send_error(400)
            return
        raw = json.dumps({"results": [
            {"title": "Guide", "url": "https://example.org/guide", "content": "Local setup"},
            {"title": "Unsafe", "url": "javascript:alert(1)", "content": "Ignore"},
            {"title": "Malformed", "url": "http://[", "content": "Ignore"},
            {"title": "Credentials", "url": "https://user:password@example.org/", "content": "Ignore"},
        ]}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


class SearxTests(unittest.TestCase):
    def test_loopback_search_and_result_filter(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            client = Searx("http://127.0.0.1:" + str(server.server_port))
            results = client.search("project setup")
            self.assertEqual(len(results), 1)
            self.assertEqual(source_labels([{"tool": "web_search", "argument": "project setup",
                                              "result": json.dumps(results)}]),
                             ["web: https://example.org/guide"])
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)

    def test_remote_server_and_unavailable_source_rejected(self):
        with self.assertRaises(ValueError):
            Searx("https://example.org")

        class Provider:
            def chat(self, model, messages):
                return '{"steps":[{"tool":"web_search","argument":"project setup"}]}'

        with self.assertRaises(ValueError):
            ResearchAssistant(Provider(), "local").plan("project setup")
