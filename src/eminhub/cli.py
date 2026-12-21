"""EminHub command line."""
from pathlib import Path
import sqlite3
import sys
from .batch import propose_batch
from .cli_commands import _review_batch, dispatch
from .cli_parser import build_parser
from .ollama import Ollama
from .profile import apply_profile, default_profile


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "clone":
        from .clone import main as clone_main
        sys.exit(clone_main(sys.argv[2:]))
    parser = build_parser()
    args = parser.parse_args()
    if args.command == "handoff":
        from . import handoff
        try:
            print(handoff.preview(args.goal, args.kind, args.codex, args.antigravity,
                                  done=args.done, remaining=args.remaining, check=args.check,
                                  preferred=args.preferred, shareable=args.shareable, urgent=args.urgent))
        except ValueError as exc:
            parser.error(str(exc))
        return
    if args.command == "launch":
        profile = Path(args.profile).expanduser() if args.profile else default_profile()
        explicit = bool(args.profile)
        url = args.ollama_url
        args = parser.parse_args(["gui"])
        args.ollama_url = url
        args.profile = str(profile) if explicit or profile.is_file() else None
        args.language = "tr"
        args.stream = True
        if args.profile:
            args.language = None
            args.stream = False
    try:
        if args.command in ("chat", "gui"):
            apply_profile(args)
        dispatch(args, parser, ollama_cls=Ollama,
                 default_profile_fn=default_profile, propose_batch_fn=propose_batch)
    except (RuntimeError, ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(1, str(exc) + "\n")


if __name__ == "__main__":
    main()
