"""Local Ollama HTTP client."""
import json
import math
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import URLError
from .local_url import local_http_base

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Redirects are disabled")

class Ollama:
    def __init__(self, base="http://127.0.0.1:11434"):
        self.base = local_http_base(base)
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
        models = self.request("/api/tags").get("models")
        if not isinstance(models, list) or len(models) > 10000:
            raise ValueError("Invalid model list")
        return [m["name"] for m in models if isinstance(m, dict)
                and isinstance(m.get("name"), str) and 0 < len(m["name"]) <= 256]

    def model_info(self, model):
        if not isinstance(model, str) or not 0 < len(model) <= 256:
            raise ValueError("Select a valid local model")
        result = self.request("/api/show", {"model": model})
        capabilities = result.get("capabilities", [])
        if (not isinstance(capabilities, list) or len(capabilities) > 64
                or any(not isinstance(item, str) or len(item) > 64 for item in capabilities)):
            raise ValueError("Invalid model capabilities")
        details = result.get("details")
        details = details if isinstance(details, dict) else {}
        return {"name": model, "capabilities": capabilities,
                **{key: details[key][:128] for key in ("family", "parameter_size", "quantization_level")
                   if isinstance(details.get(key), str)}}

    def chat(self, model, messages):
        if not model:
            raise ValueError("Select a model first")
        result = self.request("/api/chat", {"model": model, "messages": messages, "stream": False})
        message = result.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or len(content) > 65536:
            raise ValueError("Invalid or oversized chat response")
        return content

    def chat_stream(self, model, messages, on_chunk):
        if not model:
            raise ValueError("Select a model first")
        body = json.dumps({"model": model, "messages": messages, "stream": True}).encode("utf-8")
        request = Request(self.base + "/api/chat", data=body, headers={"Content-Type": "application/json"})
        parts = []
        size = 0
        received = 0
        try:
            with self.opener.open(request, timeout=120) as response:
                while True:
                    line = response.readline(1024 * 1024 + 1)
                    if not line:
                        raise ValueError("Chat stream ended before completion")
                    if len(line) > 1024 * 1024:
                        raise ValueError("Chat stream line exceeds size limit")
                    received += len(line)
                    if received > 8 * 1024 * 1024:
                        raise ValueError("Chat stream exceeds response limit")
                    item = json.loads(line)
                    if not isinstance(item, dict) or item.get("error"):
                        raise ValueError("Invalid chat stream response")
                    message = item.get("message", {})
                    content = message.get("content", "") if isinstance(message, dict) else None
                    if not isinstance(content, str):
                        raise ValueError("Invalid chat stream content")
                    size += len(content)
                    if size > 65536:
                        raise ValueError("Chat stream exceeds size limit")
                    parts.append(content)
                    if content:
                        on_chunk(content)
                    if item.get("done") is True:
                        return "".join(parts)
        except (OSError, URLError, ValueError) as exc:
            raise RuntimeError("Ollama stream failed: " + str(exc)) from exc

    def structured_chat(self, model, messages, schema):
        if not model or not isinstance(schema, dict):
            raise ValueError("Select a model and provide a JSON schema")
        result = self.request("/api/chat", {
            "model": model, "messages": messages, "format": schema, "stream": False,
        })
        message = result.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or len(content) > 65536:
            raise ValueError("Invalid structured response")
        return content

    def embed(self, model, texts):
        if not model or not isinstance(texts, list) or not 1 <= len(texts) <= 8:
            raise ValueError("Select a model and provide 1 to 8 texts")
        if any(not isinstance(item, str) or len(item) > 4000 for item in texts):
            raise ValueError("Embedding input exceeds size limit")
        vectors = self.request("/api/embed", {"model": model, "input": texts}).get("embeddings")
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise ValueError("Invalid embedding response")
        width = None
        for vector in vectors:
            if not isinstance(vector, list) or not 1 <= len(vector) <= 4096:
                raise ValueError("Invalid embedding vector")
            if width is not None and len(vector) != width:
                raise ValueError("Embedding dimensions differ")
            width = len(vector)
            if any(isinstance(value, bool) or not isinstance(value, (int, float))
                   or not math.isfinite(value) for value in vector):
                raise ValueError("Invalid embedding value")
        return vectors
