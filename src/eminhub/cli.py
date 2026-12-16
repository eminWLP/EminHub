"""EminHub command line."""
import argparse
from .ollama import Ollama
from .chat import Chat

def main():
    parser = argparse.ArgumentParser(prog="eminhub")
    parser.add_argument("command", choices=["status", "chat", "gui"])
    parser.add_argument("--model")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    args = parser.parse_args()
    try:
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
                print("Select a model using --model. Available:", ", ".join(models))
                return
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
    except (RuntimeError, ValueError) as exc:
        parser.exit(1, str(exc) + "\n")

if __name__ == "__main__":
    main()
