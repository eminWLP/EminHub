"""Local Ollama HTTP client."""
import json
import math
import http.client
import queue
import re
import socket
import threading
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import URLError
from .local_url import local_http_base

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Redirects are disabled")


def installed_model_name(model, names):
    """Resolve Ollama's implicit :latest tag without guessing other tags."""
    if not isinstance(model, str) or not 0 < len(model) <= 256:
        return None
    if model in names:
        return model
    if ":" not in model.rsplit("/", 1)[-1] and model + ":latest" in names:
        return model + ":latest"
    return None


def read_chat_stream(response, on_chunk, cancel_event=None):
    parts, size, received = [], 0, 0
    while True:
        if cancel_event and cancel_event.is_set():
            raise RuntimeError("Response stopped")
        line = response.readline(1024 * 1024 + 1)
        if not line or len(line) > 1024 * 1024:
            raise ValueError("Invalid or incomplete chat stream")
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
            if cancel_event and cancel_event.is_set():
                raise RuntimeError("Response stopped")
            return "".join(parts)

class Ollama:
    def __init__(self, base="http://127.0.0.1:11434", *, think=None):
        if think is not None and type(think) is not bool:
            raise ValueError("Thinking mode must be a boolean")
        self.think = think
        self.base = local_http_base(base)
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def _chat_payload(self, model, messages, *, stream, think=None):
        mode = self.think if think is None else think
        payload = {"model": model, "messages": messages, "stream": stream}
        if mode is not None:
            payload["think"] = mode
        return payload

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

    def _local_models(self):
        models = self.request("/api/tags").get("models")
        if not isinstance(models, list) or len(models) > 10000:
            raise ValueError("Invalid model list")
        local = {}
        for item in models:
            if not isinstance(item, dict):
                continue
            name = item.get("name")
            if (not isinstance(name, str) or not 0 < len(name) <= 256
                    or name.lower().endswith("cloud")
                    or item.get("remote_model") or item.get("remote_host")):
                continue
            local[name] = item
        return local

    def models(self):
        return list(self._local_models())

    def require_local_model(self, model):
        """Only send user data to a model listed as local by this Ollama server."""
        if not isinstance(model, str) or not 0 < len(model) <= 256:
            raise ValueError("Select a valid local model")
        models = self._local_models()
        name = installed_model_name(model, models)
        if name is None:
            raise ValueError("Model is unavailable or is not a local model")
        return name, models[name]

    def model_digest(self, model):
        _, entry = self.require_local_model(model)
        value = entry.get("digest")
        if isinstance(value, str) and value.startswith("sha256:"):
            value = value[7:]
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", value):
            raise ValueError("Ollama did not provide a valid model digest")
        return value.lower()

    def model_info(self, model):
        model, _ = self.require_local_model(model)
        result = self.request("/api/show", {"model": model})
        if result.get("remote_model") or result.get("remote_host"):
            raise ValueError("Remote models are disabled")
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
        model, _ = self.require_local_model(model)
        result = self.request("/api/chat", self._chat_payload(model, messages, stream=False))
        message = result.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or len(content) > 65536:
            raise ValueError("Invalid or oversized chat response")
        return content

    def chat_stream(self, model, messages, on_chunk, *, think=None):
        if think is not None and type(think) is not bool:
            raise ValueError("Thinking mode must be a boolean")
        model, _ = self.require_local_model(model)
        payload = self._chat_payload(model, messages, stream=True, think=think)
        body = json.dumps(payload).encode("utf-8")
        request = Request(self.base + "/api/chat", data=body, headers={"Content-Type": "application/json"})
        try:
            with self.opener.open(request, timeout=120) as response:
                return read_chat_stream(response, on_chunk)
        except (OSError, URLError, ValueError) as exc:
            raise RuntimeError("Ollama stream failed: " + str(exc)) from exc

    def chat_stream_cancellable(self, model, messages, on_chunk, cancel_event):
        """Allow cancellation even while Ollama is preparing its first token."""
        if cancel_event.is_set():
            raise RuntimeError("Response stopped")
        from urllib.parse import urlsplit
        address = urlsplit(self.base)
        events = queue.Queue(maxsize=32)
        stopped = threading.Event()
        active_socket = []

        def publish(kind, value):
            while not stopped.is_set():
                try:
                    events.put((kind, value), timeout=0.05)
                    return
                except queue.Full:
                    pass
            raise RuntimeError("Response stopped")

        def read_response():
            connection = None
            try:
                local_model, _ = self.require_local_model(model)
                if stopped.is_set():
                    return
                connection = http.client.HTTPConnection(address.hostname, address.port or 80, timeout=120)
                payload = self._chat_payload(local_model, messages, stream=True)
                body = json.dumps(payload).encode("utf-8")
                connection.request("POST", "/api/chat", body, {"Content-Type": "application/json"})
                active_socket.append(connection.sock)
                if stopped.is_set():
                    return
                try:
                    # Keep ownership of the socket until the response has been read.
                    with http.client.HTTPResponse(connection.sock) as response:
                        response.begin()
                        if response.status != 200:
                            raise ValueError("HTTP " + str(response.status))
                        answer = read_chat_stream(response, lambda part: publish("chunk", part), stopped)
                except (OSError, http.client.HTTPException, ValueError) as exc:
                    raise RuntimeError("Ollama stream failed: " + str(exc)) from exc
            except Exception as exc:
                if not stopped.is_set():
                    try:
                        publish("error", exc)
                    except RuntimeError:
                        pass
                return
            finally:
                if connection:
                    connection.close()
            if not stopped.is_set():
                try:
                    publish("done", answer)
                except RuntimeError:
                    pass

        threading.Thread(target=read_response, daemon=True).start()
        completed = False
        try:
            while True:
                if cancel_event.is_set():
                    raise RuntimeError("Response stopped")
                try:
                    kind, value = events.get(timeout=0.05)
                except queue.Empty:
                    continue
                if cancel_event.is_set():
                    raise RuntimeError("Response stopped")
                if kind == "chunk":
                    on_chunk(value)
                elif kind == "error":
                    raise value
                else:
                    completed = True
                    return value
        finally:
            stopped.set()
            if not completed and active_socket:
                try:
                    active_socket[0].shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def structured_chat(self, model, messages, schema):
        if not model or not isinstance(schema, dict):
            raise ValueError("Select a model and provide a JSON schema")
        model, _ = self.require_local_model(model)
        payload = self._chat_payload(model, messages, stream=False)
        payload["format"] = schema
        result = self.request("/api/chat", payload)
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
        model, _ = self.require_local_model(model)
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
