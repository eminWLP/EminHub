"""Local Ollama HTTP client."""
import json
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import URLError

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Redirects are disabled")

class Ollama:
    def __init__(self, base="http://127.0.0.1:11434"):
        from urllib.parse import urlsplit
        parsed = urlsplit(base)
        if (parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1", "localhost", "::1")
                or parsed.username or parsed.password or parsed.query or parsed.fragment
                or parsed.path not in ("", "/")):
            raise ValueError("Ollama must use a loopback HTTP address")
        self.base = base.rstrip("/")
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def request(self, path, data=None):
        body = None if data is None else json.dumps(data).encode("utf-8")
        req = Request(self.base + path, data=body, headers={"Content-Type": "application/json"})
        try:
            with self.opener.open(req, timeout=120 if data else 5) as response:
                raw = response.read(8 * 1024 * 1024 + 1)
            if len(raw) > 8 * 1024 * 1024:
                raise ValueError("Ollama response exceeds size limit")
            result = json.loads(raw)
            if not isinstance(result, dict):
                raise ValueError("Invalid Ollama response")
            if result.get("error"):
                raise ValueError(str(result["error"]))
            return result
        except (OSError, URLError, ValueError) as exc:
            raise RuntimeError("Ollama request failed: " + str(exc)) from exc

    def models(self):
        return [m["name"] for m in self.request("/api/tags").get("models", [])
                if isinstance(m, dict) and isinstance(m.get("name"), str)]

    def chat(self, model, messages):
        if not model:
            raise ValueError("Select a model first")
        result = self.request("/api/chat", {"model": model, "messages": messages, "stream": False})
        return str(result.get("message", {}).get("content", ""))
