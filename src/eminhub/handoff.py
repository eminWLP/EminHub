"""Prepare a local handoff. Never invoke providers or inspect user files."""
from .clone import SECRET
from .workspace import Workspace, digest
import json
import re
import unicodedata
from datetime import datetime, timezone

KINDS = ("mechanical", "local", "code", "review", "research", "design")
STATES = ("unknown", "available", "low", "exhausted")
HANDOFF_SECRET = re.compile(
    r"""\b(?:[a-z0-9]+[_-])*(?:api[_-]?key|password|token|secret|parola|şifre)["']?\s*[:=]\s*["']?[^\s"']{8,}"""
    r"|\b(?:authorization\s*:\s*)?bearer\s+[a-z0-9._~+/-]{8,}"
    r"|\bgithub_pat_[a-z0-9_]{20,}\b",
    re.IGNORECASE,
)


def plan(kind, codex="unknown", antigravity="unknown", *, shareable=False,
         preferred="auto", urgent=False):
    quotas = {"codex": codex, "antigravity": antigravity}
    if kind not in KINDS or any(v not in STATES for v in quotas.values()):
        raise ValueError("Invalid task or quota state")
    if preferred != "auto" and preferred not in quotas:
        raise ValueError("Invalid agent")
    if kind == "mechanical":
        return "tools", "Tekrarlı işi yerel araçlarla yap."
    if kind == "local" or not shareable:
        return "local", "İçeriği yerelde tut. Gerekirse paylaşılabilir bir özet hazırla."
    first = preferred if preferred != "auto" else (
        "codex" if kind in ("code", "review") else "antigravity")
    order = [first, next(agent for agent in quotas if agent != first)]
    for state in (("available", "low") if urgent else ("available",)):
        for agent in order:
            if quotas[agent] == state:
                return agent, ("Acil iş için düşük kota kullanılabilir." if state == "low"
                               else "Bildirilen ücretsiz kota uygun.")
    return "wait", "Kotaları kontrol et veya yenilenmesini bekle. Yerel hazırlık sürebilir."


def preview(goal, kind, codex="unknown", antigravity="unknown", *, done="", remaining="",
            check="", shareable=False, preferred="auto", urgent=False):
    fields = (goal, done, remaining, check)
    if any(not isinstance(value, str) for value in fields) or not goal.strip() or sum(map(len, fields)) > 4000:
        raise ValueError("Görev boş olamaz. Toplam sınır 4000 karakter.")
    if any(SECRET.search(value) or HANDOFF_SECRET.search(value) for value in fields):
        raise ValueError("Olası gizli bilgi bulundu. Metni temizle.")
    agent, reason = plan(kind, codex, antigravity, shareable=shareable,
                         preferred=preferred, urgent=urgent)
    lines = [f"Öneri — {agent}", reason, "Yalnızca yerel önizleme. Hiçbir şey gönderilmedi."]
    if agent in ("codex", "antigravity"):
        lines.append("Göndermeden önce tüm metni ve ajanın erişim izinlerini kontrol et.")
    lines.extend(["", "# Görev", goal.strip()])
    for label, value in (("Doğrulanan işler", done), ("Kalan iş", remaining),
                         ("Kabul testi", check)):
        if value.strip():
            lines.extend(["", "## " + label, value.strip()])
    lines.extend(["", "Önce mevcut durumu doğrula. Yalnız atanmış kapsamda çalış.",
                  "Ücretli hizmet kullanma. Onaysız silme, gönderim veya yayınlama yapma.",
                  "Teslimde değişen dosyaları, test sonuçlarını ve kalan işi belirt."])
    return "\n".join(lines)


def register(commands):
    parser = commands.add_parser("handoff", help="Preview a free agent task locally")
    parser.add_argument("goal")
    parser.add_argument("--kind", choices=KINDS, required=True)
    for agent in ("codex", "antigravity"):
        parser.add_argument("--" + agent, choices=STATES, default="unknown")
    parser.add_argument("--preferred", choices=("auto", "codex", "antigravity"), default="auto")
    for key in ("done", "remaining", "check"):
        parser.add_argument("--" + key, default="")
    parser.add_argument("--shareable", action="store_true", help="Allow external suggestions only")
    parser.add_argument("--urgent", action="store_true", help="Consider low quotas")
    save = commands.add_parser("handoff-save", help="Save a local task checkpoint")
    save.add_argument("--root", required=True)
    save.add_argument("--name", required=True)
    save.add_argument("--goal", required=True)
    save.add_argument("--kind", choices=KINDS, required=True)
    for key in ("done", "remaining", "check"):
        save.add_argument("--" + key, default="")
    save.add_argument("--path", action="append", default=[])
    save.add_argument("--approve", action="store_true")
    resume = commands.add_parser("handoff-resume", help="Review a saved local task checkpoint")
    resume.add_argument("--root", required=True)
    resume.add_argument("--name", required=True)


def checkpoint_path(name):
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) or len(name) > 64:
        raise ValueError("Invalid checkpoint name")
    return "workspaces/handoffs/" + name + ".json"


_SOURCE_TYPES = frozenset(
    "md txt py json toml yaml yml cs rs js ts tsx jsx html css c h cpp hpp go java sql ps1".split()
)
_EXCLUDED = frozenset(
    "__pycache__ venv node_modules memory private workspaces dist target build gcloud "
    "credentials.json application_default_credentials.json service-account.json secrets.json".split()
)
_DEVICES = frozenset(
    ["con", "prn", "aux", "nul", "conin$", "conout$", "clock$"]
    + [prefix + digit for prefix in ("com", "lpt") for digit in "0123456789¹²³"]
)


def _validate_sources(paths):
    if isinstance(paths, (str, bytes)) or len(paths) > 5:
        raise ValueError("Select at most five distinct source files")
    seen = set()
    for path in paths:
        if not isinstance(path, str) or len(path.encode("utf-8")) > 4096:
            raise ValueError("Invalid source path")
        name = path.lower().replace("\\", "/")
        parts = name.split("/")
        if (name in seen or SECRET.search(path) or HANDOFF_SECRET.search(path)
                or name.startswith(("assets/raw/", "assets/files/"))
                or parts[-1].rpartition(".")[2] not in _SOURCE_TYPES or "." not in parts[-1]
                or any(not part or part in _EXCLUDED or part.startswith((".", "id_"))
                       or part.endswith((" ", ".")) or ".tfstate" in part
                       or part.split(".", 1)[0].rstrip(" ") in _DEVICES for part in parts)
                or any(c in '<>:"|?*~' or unicodedata.category(c) == "Cc" for c in name)):
            raise ValueError("Invalid or duplicate source path")
        seen.add(name)


def _source_bytes(ws, source):
    raw = ws.read_bytes(source)
    if raw is not None:
        if b"\0" in raw:
            raise ValueError("Expected a UTF-8 text source")
        raw.decode("utf-8")
    return raw


def _unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate checkpoint field")
    return fields


def save_checkpoint(root, name, goal, kind, *, done="", remaining="", check="", paths=(), approved=False):
    path = checkpoint_path(name)
    preview(goal, kind, done=done, remaining=remaining, check=check)
    _validate_sources(paths)
    ws = Workspace(root)
    sources = {}
    for source in sorted(paths):
        raw = _source_bytes(ws, source)
        if raw is None:
            raise FileNotFoundError(source)
        sources[source] = digest(raw)
    record = {"version": 1, "created": datetime.now(timezone.utc).isoformat(), "goal": goal,
              "kind": kind, "done": done, "remaining": remaining, "check": check, "sources": sources}
    if ws.read_bytes(path) is not None:
        raise FileExistsError("Use a new checkpoint name")
    if approved:
        destination = ws.path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        proposal = ws.propose(path, json.dumps(record, ensure_ascii=False, indent=2) + "\n")
        if proposal.before_hash is not None:
            raise FileExistsError("Use a new checkpoint name")
        ws.apply(proposal, approved=True)
    return record


def resume_checkpoint(root, name):
    ws = Workspace(root)
    text = ws.read(checkpoint_path(name))
    if len(text.encode("utf-8")) > 131072:
        raise ValueError("Task checkpoint too large")
    record = json.loads(text, object_pairs_hook=_unique_fields)
    if (not isinstance(record, dict) or set(record) != {"version", "created", "goal", "kind",
            "done", "remaining", "check", "sources"} or type(record["version"]) is not int or record["version"] != 1
            or not isinstance(record["sources"], dict) or len(record["sources"]) > 5):
        raise ValueError("Invalid task checkpoint")
    created = record["created"]
    if (not isinstance(created, str) or not 1 <= len(created.encode("utf-8")) <= 64
            or any(unicodedata.category(c) == "Cc" for c in created)):
        raise ValueError("Invalid checkpoint timestamp")
    _validate_sources(record["sources"])
    preview(record["goal"], record["kind"], done=record["done"], remaining=record["remaining"], check=record["check"])
    changed = []
    rows = []
    if any(not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected)
           for expected in record["sources"].values()):
        raise ValueError("Invalid source fingerprint")
    # Studio stores sources in a sorted JSON map, including older unsorted input.
    for path, expected in sorted(record["sources"].items()):
        try:
            raw = _source_bytes(ws, path)
        except FileNotFoundError:
            state = "missing"
        except (OSError, ValueError):
            state = "unavailable"
        else:
            if raw is None:
                state = "missing"
            else:
                state = "unchanged" if digest(raw) == expected else "changed"
        rows.append({"path": path, "state": state})
        if state != "unchanged":
            changed.append(path)
    return {"checkpoint": record, "sources": rows, "changed_sources": changed,
            "requires_review": bool(changed)}
