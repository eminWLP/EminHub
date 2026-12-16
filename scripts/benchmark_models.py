"""Opt-in sequential Ollama benchmark. Does not pull or unload models."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from eminhub.bench_runtime import measure
from eminhub.ollama import Ollama


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", action="append", required=True)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--prompt", default="Explain a Python list in two short sentences.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    provider = Ollama()
    reports = [measure(provider, model, args.prompt, args.runs) for model in args.model]
    output = json.dumps(reports, ensure_ascii=False, indent=2)
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(output + "\n")
    else:
        print(output)


if __name__ == "__main__":
    main()
