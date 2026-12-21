"""Exercise interrupted writes through real journal review in temporary workspaces."""
import argparse
import json
from pathlib import Path
import tempfile
import time
from unittest.mock import patch

from eminhub.batch import apply_batch
from eminhub.checkpoint import review_journal
from eminhub.workspace import Workspace


class InterruptedWrite(BaseException):
    """Bypass ordinary rollback as a process interruption would."""


def cycle(index):
    # Visit all 5 x 6 combinations of interruption point and competing edit.
    stop_after = 1 + index % 5
    external = (index // 5) % 6
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) / "workspace"
        root.mkdir()
        ws = Workspace(root)
        names = [f"note{i}.txt" for i in range(5)]
        before = {}
        for i, name in enumerate(names):
            if i == 2:
                continue
            data = ("\ufeff" if i % 2 else "") + f"Önce {index}\r\n"
            before[name] = data.encode()
            (root / name).write_bytes(before[name])
        changes = [ws.propose(name, f"Sonra {index}\n") for name in names]
        recovery = Path(folder) / "recovery"
        recovery.mkdir()
        write = ws.apply

        def interrupt(proposal, **kwargs):
            write(proposal, **kwargs)
            if proposal.relative == names[stop_after - 1]:
                raise InterruptedWrite()

        with patch("eminhub.batch.tempfile.mkdtemp", return_value=str(recovery)), \
                patch.object(ws, "apply", side_effect=interrupt):
            try:
                apply_batch(ws, changes, approved=True)
            except InterruptedWrite:
                pass
            else:
                raise AssertionError("Interruption not reached")
        if external < len(names):
            (root / names[external]).write_bytes(b"external")
        journal = recovery / "journal.json"
        safe, manual = review_journal(ws, journal)
        expected_manual = [name for i, name in enumerate(names)
                           if i == external or (i == 2 and i < stop_after)]
        expected_safe = [name for i, name in enumerate(names[:stop_after])
                         if i != external and i != 2]
        if manual != expected_manual or [p.relative for p in safe] != expected_safe:
            raise AssertionError(f"Unexpected review decisions in cycle {index}")
        if safe:
            apply_batch(ws, safe, approved=True)
        for i, name in enumerate(names):
            expected = before.get(name)
            if i == external:
                expected = b"external"
            elif i == 2 and i < stop_after:
                expected = changes[i].replacement.encode()
            if ws.read_bytes(name) != expected:
                raise AssertionError(f"Incorrect recovery in cycle {index} for {name}")
        if review_journal(ws, journal) != ([], expected_manual):
            raise AssertionError("Repeated recovery proposed additional writes")
        return len(safe), len(manual)


def run(seconds, interval, report):
    if not 1 <= seconds <= 10800 or not 0.1 <= interval <= 60:
        raise ValueError("Invalid duration or interval")
    with Path(report).open("x", encoding="utf-8") as stream:
        start = time.monotonic()
        count = restored = manual = 0
        next_sample = 60
        while True:
            safe, review = cycle(count)
            count += 1
            restored += safe
            manual += review
            elapsed = time.monotonic() - start
            if elapsed >= next_sample or elapsed >= seconds:
                row = dict(seconds=round(elapsed, 2), cycles=count, restored_files=restored,
                           manual_files=manual, completed=elapsed >= seconds, target_seconds=seconds)
                print(json.dumps(row), file=stream, flush=True)
                if row["completed"]:
                    return row
                next_sample = elapsed + 60
            time.sleep(min(interval, seconds - elapsed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--interval", type=float, default=1)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.seconds, args.interval, args.report)))
