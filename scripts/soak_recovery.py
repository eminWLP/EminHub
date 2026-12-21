"""Continuously verify selected edits, conflicts and exact checkpoint recovery on synthetic files."""
import argparse
import json
from pathlib import Path
import tempfile
import time

from eminhub.batch import apply_batch, select_changes
from eminhub.checkpoint import create_checkpoint, restore_proposals
from eminhub.text_format import editor_text, restore_format
from eminhub.workspace import Workspace


def cycle(index):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) / "workspace"
        root.mkdir()
        ws = Workspace(root)
        snapshot = Path(folder) / "before.json"
        originals, replacements, proposals = {}, {}, []
        for i, ending in enumerate(("\r\n", "\n", "\r", "\r\n", "\n")):
            name = f"note{i}.md"
            raw = ("\ufeff" if i % 2 else "") + f"Başlık {index}{ending}old{ending}son"
            if i < 3:
                raw += ending
            originals[name] = raw.encode()
            (root / name).write_bytes(originals[name])
            edited = restore_format(raw, editor_text(raw).replace("old", "new"))
            replacements[name] = raw.replace("old", "new").encode()
            proposals.append(ws.propose_from_snapshot(name, edited, raw))
        first, second = index % 5, (index + 2) % 5
        chosen = select_changes(proposals, f"{first+1},{second+1}")
        selected = {f"note{first}.md", f"note{second}.md"}
        if {p.relative for p in chosen} != selected:
            raise AssertionError("Wrong selection")
        create_checkpoint(ws, list(originals), snapshot)
        if index % 3 == 0:
            last = chosen[-1].relative
            originals[last] = b"external"
            (root / last).write_bytes(originals[last])
            try:
                apply_batch(ws, chosen, approved=True)
            except ValueError as exc:
                if "changed since review" not in str(exc):
                    raise
            else:
                raise AssertionError("Stale selection was accepted")
        else:
            if set(apply_batch(ws, chosen, approved=True)) != selected:
                raise AssertionError("Wrong files applied")
            for name in originals:
                expected = replacements[name] if name in selected else originals[name]
                if ws.read_bytes(name) != expected:
                    raise AssertionError("Unexpected edit or encoding change")
            # A later edit outside the selection must survive the restore.
            other = f"note{(first + 1) % 5}.md"
            originals[other] = b"external after checkpoint"
            (root / other).write_bytes(originals[other])
            restore = select_changes(restore_proposals(ws, snapshot), f"{first+1},{second+1}")
            if set(apply_batch(ws, restore, approved=True)) != selected:
                raise AssertionError("Wrong files restored")
        if any(ws.read_bytes(name) != data for name, data in originals.items()):
            raise AssertionError("Recovery or conflict handling changed unrelated bytes")


def run(seconds, interval, report):
    if not 1 <= seconds <= 10800 or not 0.1 <= interval <= 60:
        raise ValueError("Invalid duration or interval")
    with Path(report).open("x", encoding="utf-8") as stream:
        start = time.monotonic()
        count = 0
        next_sample = 60
        while True:
            cycle(count)
            count += 1
            elapsed = time.monotonic() - start
            if elapsed >= next_sample or elapsed >= seconds:
                conflicts = (count + 2) // 3
                record = {"seconds": round(elapsed, 2), "cycles": count, "stale_rejections": conflicts,
                          "restores": count - conflicts, "completed": elapsed >= seconds}
                print(json.dumps(record), file=stream, flush=True)
                if record["completed"]:
                    return record
                next_sample = elapsed + 60
            time.sleep(min(interval, seconds - elapsed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--interval", type=float, default=3)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.seconds, args.interval, args.report)))
