"""Optional search through a user-run loopback SearxNG instance."""
import json
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, ProxyHandler

from .ollama import NoRedirect


class Searx:
    def __init__(self, base="http://127.0.0.1:8080"):
        parsed = urlsplit(base)
        if (parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1", "localhost", "::1")
                or parsed.username or parsed.password or parsed.query or parsed.fragment
                or parsed.path not in ("", "/")):
            raise ValueError("SearxNG must use a loopback HTTP address")
        self.base = base.rstrip("/")
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def search(self, query, limit=5):
        if not isinstance(query, str) or not query.strip() or len(query) > 512:
            raise ValueError("Web query must contain 1 to 512 characters")
        limit = max(1, min(int(limit), 10))
        request = Request(self.base + "/search?" + urlencode({"q": query, "format": "json"}))
        try:
            with self.opener.open(request, timeout=15) as response:
                raw = response.read(2 * 1024 * 1024 + 1)
            if len(raw) > 2 * 1024 * 1024:
                raise ValueError("SearxNG response exceeds size limit")
            payload = json.loads(raw)
        except (OSError, ValueError) as exc:
            raise RuntimeError("SearxNG request failed: " + str(exc)) from exc
        if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
            raise ValueError("Invalid SearxNG response")
        results = []
        for item in payload["results"]:
            if not isinstance(item, dict) or not isinstance(item.get("url"), str):
                continue
            url = item["url"]
            try:
                parsed = urlsplit(url)
                valid = (parsed.scheme in ("https", "http") and bool(parsed.hostname)
                         and not parsed.username and not parsed.password)
            except ValueError:
                valid = False
            if not valid:
                continue
            results.append({"title": str(item.get("title", ""))[:200], "url": url[:2000],
                            "text": str(item.get("content", ""))[:500]})
            if len(results) >= limit:
                break
        return results
