"""Read-only MCP server using JSON-RPC over standard input and output."""
import json
import sys
from .workspace import Workspace
from .knowledge import search_status, list_files, shared_path
from . import __version__

TOOLS = [
    {"name": "read_file", "description": "Read a UTF-8 file in the selected workspace.",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string", "maxLength": 4096}},
                     "required": ["path"], "additionalProperties": False}},
    {"name": "search_files", "description": "Search text in the selected workspace.",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string", "maxLength": 4096},
                     "status": {"type": "boolean", "description": "Include limits and skipped counts"},
                     "limit": {"type": "integer", "minimum": 1, "maximum": 100}},
                     "required": ["query"], "additionalProperties": False}},
]

TOOLS.append({"name": "ranked_search", "description": "Rank workspace lines by query terms.",
              "inputSchema": {"type": "object", "properties": {"query": {"type": "string", "maxLength": 4096},
                               "status": {"type": "boolean", "description": "Include limits and skipped counts"},
                              "limit": {"type": "integer", "minimum": 1, "maximum": 20}},
                              "required": ["query"], "additionalProperties": False}})
TOOLS.append({"name": "list_files", "description": "List eligible workspace files and their sizes.",
              "inputSchema": {"type": "object", "properties": {
                  "limit": {"type": "integer", "minimum": 1, "maximum": 1000}},
                  "additionalProperties": False}})

TOOLS.append({"name": "python_symbols", "description": "Find Python definitions, imports and possible calls without running code.",
              "inputSchema": {"type": "object", "properties": {
                  "symbol": {"type": "string", "maxLength": 128},
                  "limit": {"type": "integer", "minimum": 1, "maximum": 100}},
                  "required": ["symbol"], "additionalProperties": False}})
MAX_LINE = 1024 * 1024


def respond(workspace, line):
    request_id = None
    try:
        request = json.loads(line)
        if not isinstance(request, dict) or request.get("jsonrpc") != "2.0" or not isinstance(request.get("method"), str):
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid request"}}
        request_id = request.get("id")
        if "id" not in request:
            return None
        if isinstance(request_id, (dict, list, bool)):
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid id"}}
        method = request.get("method")
        params = request.get("params", {})
        if not isinstance(params, dict):
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32602, "message": "Invalid params"}}
        if method == "initialize":
            version = params.get("protocolVersion")
            result = {"protocolVersion": version if version in ("2024-11-05", "2025-03-26", "2025-06-18") else "2024-11-05",
                      "capabilities": {"tools": {}}, "serverInfo": {"name": "EminHub", "version": __version__}}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            name = params.get("name")
            args = params.get("arguments", {})
            try:
                if not isinstance(args, dict):
                    raise ValueError("Invalid arguments")
                if name == "read_file":
                    if (set(args) != {"path"} or not isinstance(args.get("path"), str)
                            or not 0 < len(args["path"]) <= 4096):
                        raise ValueError("Invalid path")
                    shared_path(workspace, args["path"])
                    value = workspace.read(args["path"])
                elif name == "python_symbols":
                    from .symbols import lookup
                    if set(args) - {"symbol", "limit"}:
                        raise ValueError("Invalid arguments")
                    value = json.dumps(lookup(workspace, args.get("symbol"), args.get("limit", 50)))
                elif name == "list_files":
                    if set(args) - {"limit"} or ("limit" in args and
                            (type(args["limit"]) is not int or not 1 <= args["limit"] <= 1000)):
                        raise ValueError("Invalid limit")
                    value = json.dumps(list_files(workspace, args.get("limit", 100)), ensure_ascii=False)
                elif name in ("search_files", "ranked_search"):
                    maximum = 20 if name == "ranked_search" else 100
                    if (set(args) - {"query", "limit", "status"} or not isinstance(args.get("query"), str)
                            or type(args.get("status", False)) is not bool
                            or ("limit" in args and (type(args["limit"]) is not int
                                                       or not 1 <= args["limit"] <= maximum))):
                        raise ValueError("Invalid query")
                    found = search_status(workspace, args["query"], args.get("limit", 20),
                                          ranked=name == "ranked_search")
                    value = json.dumps(found if args.get("status") else found["rows"], ensure_ascii=False)
                else:
                    raise ValueError("Unknown tool")
                result = {"content": [{"type": "text", "text": value}]}
            except (OSError, ValueError, KeyError, TypeError) as exc:
                result = {"isError": True, "content": [{"type": "text", "text": str(exc)}]}
        else:
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": "Method not found"}}
        return {"jsonrpc": "2.0", "id": request_id, "result": result}
    except (ValueError, UnicodeError, RecursionError):
        return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32700, "message": "Parse error"}}


def serve(root):
    workspace = Workspace(root)
    while True:
        line = sys.stdin.buffer.readline(MAX_LINE + 1)
        if not line:
            return
        if len(line) > MAX_LINE:
            while not line.endswith(b"\n"):
                line = sys.stdin.buffer.readline(MAX_LINE + 1)
                if not line:
                    break
            print(json.dumps({"jsonrpc": "2.0", "id": None,
                              "error": {"code": -32600, "message": "Request too large"}}), flush=True)
            continue
        response = respond(workspace, line)
        if response is not None:
            print(json.dumps(response, ensure_ascii=True), flush=True)
