"""Opt-in local task measurements. No prompts, filenames or account identifiers."""
from datetime import datetime, timezone
import json
import math
from statistics import median
import uuid

from .workspace import Workspace

PATH = "workspaces/task-metrics.json"
KINDS = ("mechanical", "local", "code", "review", "research", "design")
AGENTS = ("tools", "local", "codex", "antigravity")
PERIODS = ("baseline", "followup")

def register(commands):
    parser = commands.add_parser("metrics", help="Record or summarize local task measurements")
    actions = parser.add_subparsers(dest="action", required=True)
    save = actions.add_parser("record")
    save.add_argument("--root", required=True)
    save.add_argument("--kind", choices=KINDS, required=True)
    save.add_argument("--agent", choices=AGENTS, required=True)
    save.add_argument("--period", choices=PERIODS, required=True)
    save.add_argument("--seconds", type=float, required=True)
    save.add_argument("--reexplanations", type=int, required=True)
    for key in ("quota-interrupted", "accepted"):
        save.add_argument("--" + key, choices=("yes", "no"), required=True)
    save.add_argument("--approve", action="store_true")
    view = actions.add_parser("report")
    view.add_argument("--root", required=True)
    view.add_argument("--kind", choices=KINDS)
    view.add_argument("--agent", choices=AGENTS)


def validate(entry):
    if (not isinstance(entry, dict) or set(entry) != {"id", "date", "kind", "agent", "period",
            "seconds", "reexplanations", "quota_interrupted", "accepted"}
            or entry["kind"] not in KINDS or entry["agent"] not in AGENTS or entry["period"] not in PERIODS
            or type(entry["seconds"]) not in (int, float) or not 0 < entry["seconds"] <= 86400
            or type(entry["reexplanations"]) is not int or not 0 <= entry["reexplanations"] <= 1000
            or type(entry["quota_interrupted"]) is not bool or type(entry["accepted"]) is not bool):
        raise ValueError("Invalid task measurement")
    try:
        uuid.UUID(entry["id"])
        datetime.fromisoformat(entry["date"])
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("Invalid measurement identity or date") from exc


def load(workspace):
    return _decode(workspace.read_bytes(PATH))


def _decode(raw):
    entries = json.loads(raw) if raw is not None else []
    if not isinstance(entries, list) or len(entries) > 1000:
        raise ValueError("Invalid measurement log")
    seen = set()
    for entry in entries:
        validate(entry)
        identity = uuid.UUID(entry["id"])
        if identity in seen:
            raise ValueError("Duplicate measurement identifier")
        seen.add(identity)
    return entries


def record(root, kind, agent, period, seconds, reexplanations, quota_interrupted, accepted, approved=False):
    ws = Workspace(root)
    entry = {"id": str(uuid.uuid4()), "date": datetime.now(timezone.utc).isoformat(), "kind": kind,
             "agent": agent, "period": period, "seconds": seconds, "reexplanations": reexplanations,
             "quota_interrupted": quota_interrupted, "accepted": accepted}
    validate(entry)
    if approved:
        path = ws.path(PATH)
        path.parent.mkdir(parents=True, exist_ok=True)
        # Build the proposal from the same snapshot used to check for concurrent edits.
        raw = ws.read_bytes(PATH)
        entries = _decode(raw)
        if len(entries) >= 1000:
            raise ValueError("Measurement log is full")
        proposal = ws.propose(PATH, json.dumps(entries + [entry], indent=2) + "\n")
        from .workspace import digest
        if proposal.before_hash != digest(raw):
            raise ValueError("Measurement log changed; retry")
        ws.apply(proposal, approved=True)
    return entry


def summarize(rows):
    times = sorted(row["seconds"] for row in rows)
    accepted_times = [row["seconds"] for row in rows if row["accepted"]]
    interrupted = sum(row["quota_interrupted"] for row in rows)
    return {"count": len(rows), "median_seconds": median(times) if times else None,
            "p95_seconds": times[math.ceil(.95 * len(times)) - 1] if times else None,
            "accepted": len(accepted_times),
            "accepted_median_seconds": median(accepted_times) if accepted_times else None,
            "acceptance_percent": round(100 * len(accepted_times) / len(rows), 2) if rows else None,
            "quota_interruptions": interrupted,
            "quota_interruption_percent": round(100 * interrupted / len(rows), 2) if rows else None,
            "reexplanations": sum(row["reexplanations"] for row in rows)}


def _periods(rows):
    return {period: summarize([r for r in rows if r["period"] == period]) for period in PERIODS}


def _change(periods):
    before, after = periods["baseline"], periods["followup"]
    if not before["count"] or not after["count"]:
        return None
    def delta(key):
        if before[key] is None or after[key] is None:
            return None
        return round(after[key] - before[key], 2)
    return {"accepted_median_seconds": delta("accepted_median_seconds"),
            "acceptance_percentage_points": delta("acceptance_percent"),
            "quota_interruption_percentage_points": delta("quota_interruption_percent")}


def report(root, kind=None, agent=None):
    entries = [r for r in load(Workspace(root))
               if (kind is None or r["kind"] == kind) and (agent is None or r["agent"] == agent)]
    groups = {}
    for row in entries:
        groups.setdefault(row["kind"] + "/" + row["agent"], []).append(row)
    grouped = {key: _periods(groups[key]) for key in sorted(groups)}
    return {"periods": _periods(entries), "by_kind_agent": grouped,
            "changes": {key: _change(periods) for key, periods in grouped.items()}}
