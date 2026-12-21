"""JSON-RPC messages shared by local clients."""
import json

REQUESTS = set("initialize thread/start thread/resume thread/fork thread/read turn/start turn/interrupt approval/respond".split())
EVENTS = set("initialized thread/started turn/started turn/completed item/started item/delta item/completed approval/requested".split())
ITEMS = set("user_message assistant_message plan file_read patch_apply command_exec approval_request diff_summary error".split())


def validate(msg):
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
        raise ValueError("Expected JSON-RPC 2.0")
    if "id" in msg and type(msg["id"]) not in (str, int):
        raise ValueError("Invalid id")
    if "method" in msg:
        names = REQUESTS if "id" in msg else EVENTS
        if (not isinstance(msg["method"], str) or msg["method"] not in names
                or not isinstance(msg.get("params", {}), dict) or {"result", "error"} & msg.keys()):
            raise ValueError("Invalid method or parameters")
    elif "id" not in msg or ("result" in msg) == ("error" in msg):
        raise ValueError("Invalid response")
    return msg


def encode(msg):
    return json.dumps(validate(msg), ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def decode(line):
    return validate(json.loads(line))
