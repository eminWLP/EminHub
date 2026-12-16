from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest


class LocalModelHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/api/tags":
            self.send_error(404)
            return
        raw = json.dumps({"models": [{"name": "chat", "digest": "a" * 64},
                                     {"name": "embed", "digest": "b" * 64}]}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/embed":
            result = {"embeddings": [[1.0, 0.1] for _ in payload["input"]]}
        elif self.path == "/api/chat":
            content = ('{"steps":[{"tool":"search_hybrid","argument":"python"}]}'
                       if "format" in payload else "Python setup is in guide.txt")
            result = {"message": {"content": content}}
        else:
            self.send_error(404)
            return
        raw = json.dumps(result).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


class EndToEndTests(unittest.TestCase):
    def test_build_query_and_reviewed_research(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), LocalModelHandler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with tempfile.TemporaryDirectory() as folder:
                root = Path(folder) / "workspace"
                root.mkdir()
                (root / "guide.txt").write_text("Python setup guide", encoding="utf-8")
                database = Path(folder) / "index.sqlite3"
                url = "http://127.0.0.1:" + str(server.server_port)
                env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))

                def run(*args, input_text=None):
                    return subprocess.run([sys.executable, "-m", "eminhub", "--ollama-url", url, *args],
                                          input=input_text, capture_output=True, text=True,
                                          encoding="utf-8", env=env, check=True).stdout

                report = json.loads(run("index", "build", "--root", str(root), "--database",
                                        str(database), "--model", "embed"))
                self.assertEqual(report["updated_files"], 1)
                results = json.loads(run("hybrid", "--root", str(root), "--database",
                                         str(database), "--model", "embed", "python"))
                self.assertEqual(results[0]["sources"], ["text", "semantic"])
                answer = run("ask", "--root", str(root), "--index-db", str(database),
                             "--embedding-model", "embed", "--model", "chat", "Where is setup?",
                             input_text="yes\n")
                self.assertIn("guide.txt", answer)
                self.assertIn("Python setup is in guide.txt", answer)
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)
