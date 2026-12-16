"""Command-line entry point for EminHub."""
from __future__ import annotations

import argparse
import json
from urllib.error import URLError
from urllib.request import urlopen


def check_ollama(url: str) -> dict[str, object]:
    """Return local Ollama health and available model names."""
    endpoint = url.rstrip("/") + "/api/tags"
    try:
        with urlopen(endpoint, timeout=2) as response:
            payload = json.loads(response.read().decode("utf-8"))
        models = [item.get("name", "") for item in payload.get("models", [])]
        return {"available": True, "models": models}
    except (OSError, URLError, TimeoutError, json.JSONDecodeError):
        return {"available": False, "models": []}


def main() -> None:
    parser = argparse.ArgumentParser(prog="eminhub", description="Local-first AI workspace")
    parser.add_argument("command", choices=("status",), help="Action to run")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    args = parser.parse_args()
    if args.command == "status":
        result = check_ollama(args.ollama_url)
        print("Ollama: " + ("available" if result["available"] else "not detected"))
        if result["models"]:
            print("Models: " + ", ".join(result["models"]))


if __name__ == "__main__":
    main()
