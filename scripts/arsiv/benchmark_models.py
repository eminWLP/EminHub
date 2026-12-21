"""Opt-in sequential Ollama benchmark. Does not pull or unload models."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from eminhub.bench_runtime import measure
from eminhub.ollama import Ollama


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", action="append", required=True)
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    parser.add_argument("--think", action=argparse.BooleanOptionalAction, default=None,
                        help="Request thinking on or off. Omit for model defaults.")
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--prompt", default="Explain a Python list in two short sentences.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output and args.output.exists():
        parser.error("Choose a new report path")
    try:
        provider = Ollama(args.ollama_url)
        reports = [measure(provider, model, args.prompt, args.runs, think=args.think)
                   for model in args.model]
    except (ValueError, RuntimeError, OSError) as exc:
        parser.error(str(exc))
    output = json.dumps(reports, ensure_ascii=False, indent=2)
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(output + "\n")
    else:
        print(output)


if __name__ == "__main__":
    main()
