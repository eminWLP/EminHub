"""EminHub command line."""
import argparse
import json
from .ollama import Ollama
from .chat import Chat
from .workspace import Workspace
from .knowledge import search

def main():
    parser = argparse.ArgumentParser(prog="eminhub")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status")
    for name in ("chat", "gui"):
        commands.add_parser(name).add_argument("--model")
    mcp = commands.add_parser("mcp")
    mcp.add_argument("--root", required=True)
    find = commands.add_parser("search")
    find.add_argument("--root", required=True)
    find.add_argument("query")
    find.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    try:
        if args.command == "mcp":
            from .mcp_server import serve
            serve(args.root)
            return
        if args.command == "search":
            print(json.dumps(search(Workspace(args.root), args.query, args.limit), ensure_ascii=False, indent=2))
            return
        provider = Ollama(args.ollama_url)
        if args.command == "status":
            print("Ollama models:", ", ".join(provider.models()) or "(none)")
        elif args.command == "gui":
            from .gui import launch
            launch(provider, args.model)
        else:
            models = provider.models()
            model = args.model or (models[0] if len(models) == 1 else None)
            if not model:
                parser.exit(1, "Select a model using --model. Available: " + ", ".join(models) + "\n")
            chat = Chat(model, provider)
            print("Enter /quit to exit.")
            while True:
                try:
                    message = input("> ")
                except (EOFError, KeyboardInterrupt):
                    break
                if message == "/quit":
                    break
                if message.strip():
                    print(chat.send(message))
    except (RuntimeError, ValueError, OSError) as exc:
        parser.exit(1, str(exc) + "\n")

if __name__ == "__main__":
    main()
