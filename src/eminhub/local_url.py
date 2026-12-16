"""Validate local service addresses without relying on DNS for localhost."""
from urllib.parse import urlsplit


def local_http_base(base):
    if not isinstance(base, str) or any(c.isspace() or ord(c) < 32 for c in base):
        raise ValueError("Invalid local HTTP address")
    parsed = urlsplit(base)
    if (parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1", "localhost", "::1")
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment or parsed.path not in ("", "/")):
        raise ValueError("Service must use a loopback HTTP address")
    port = parsed.port
    if port == 0:
        raise ValueError("Invalid service port")
    host = "[::1]" if parsed.hostname == "::1" else "127.0.0.1"
    return "http://" + host + (":" + str(port) if port is not None else "")
