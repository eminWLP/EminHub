"""Exercise task exchange in both directions with isolated synthetic files."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from eminhub.handoff import resume_checkpoint, save_checkpoint


def verify(cli):
    with tempfile.TemporaryDirectory(prefix="eminhub-exchange-") as tmp:
        work = Path(tmp)
        project = work / "proje"
        project.mkdir()
        names = ["01-çekim.md", "02-kamera.py", "03-plan.txt", "04-notlar.md"]
        marker = "synthetic source body 🎬"
        for name in names:
            (project / name).write_bytes((marker + "\r\n").encode())

        def rust(action, path, request=None):
            command = [cli, action, project, path]
            if request is not None:
                command.append("--approve")
            result = subprocess.run(command, cwd=work, capture_output=True, timeout=15,
                                    input=json.dumps(request).encode() if request else b"")
            result.check_returncode()
            return json.loads(result.stdout)

        goal = "Işık planını incele 🎥"
        selection = list(reversed(names))
        save_checkpoint(project, "python", goal, "review", paths=selection, approved=True)
        folder = project / "workspaces/handoffs"
        other = work / "studio.json"
        rust("handoff-save", other, {"goal": goal, "kind": "review", "paths": selection})
        with (folder / "studio.json").open("xb") as dest:
            dest.write(other.read_bytes())

        def compare(states):
            for name in ("python", "studio"):
                path = folder / (name + ".json")
                left = resume_checkpoint(project, name)
                right = rust("handoff-review", path)
                expected = [{"path": p, "state": s} for p, s in zip(names, states, strict=True)]
                changed = [item["path"] for item in expected if item["state"] != "unchanged"]
                if (left != right or left["checkpoint"]["goal"] != goal or left["sources"] != expected
                        or left["changed_sources"] != changed or left["requires_review"] != bool(changed)
                        or marker in json.dumps(left, ensure_ascii=False)):
                    raise ValueError(f"Review mismatch for {name} checkpoint")

        compare(["unchanged"] * 4)
        (project / names[0]).write_bytes(b"changed")
        (project / names[1]).rename(project / "moved.py")
        (project / names[2]).write_bytes(b"\xff")
        compare(["changed", "missing", "unavailable", "unchanged"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cli", type=Path, default=ROOT / "dist/EminHub-Studio/eminhub-cli.exe")
    verify(parser.parse_args().cli.resolve(strict=True))
    print("Python and Studio agreed on four synthetic checkpoint reviews.")
