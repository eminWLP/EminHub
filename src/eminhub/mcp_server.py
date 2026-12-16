"""Read-only MCP server using JSON-RPC over standard input and output."""
import json
import sys
from .workspace import Workspace
from .knowledge import search

TOOLS = [
    {"name": "read_file", "description": "Read a UTF-8 file in the selected workspace.",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}},
                     "required": ["path"], "additionalProperties": False}},
    {"name": "search_files", "description": "Search text in the selected workspace.",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string"},
                     "limit": {"type": "integer", "minimum": 1, "maximum": 100}},
                     "required": ["query"], "additionalProperties": False}},
]

def serve(root):
    workspace = Workspace(root)
    for line in sys.stdin.buffer:
        if len(line) > 1024 * 1024:
            return
        request_id = None
        try:
            request = json.loads(line)
            request_id = request.get("id")
            method = request.get("method")
            if "id" not in request:
                continue
            params = request.get("params") or {}
            if method == "initialize":
                version = params.get("protocolVersion")
                result = {"protocolVersion": version if version in ("2024-11-05", "2025-03-26", "2025-06-18") else "2024-11-05",
                          "capabilities": {"tools": {}}, "serverInfo": {"name": "EminHub", "version": "0.1.0"}}
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                name = params.get("name")
                args = params.get("arguments") or {}
                try:
                    if name == "read_file":
                        value = workspace.read(args["path"])
                    elif name == "search_files":
                        value = json.dumps(search(workspace, args["query"], args.get("limit", 20)), ensure_ascii=False)
                    else:
                        raise ValueError("Unknown tool")
                    result = {"content": [{"type": "text", "text": value}]}
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    result = {"isError": True, "content": [{"type": "text", "text": str(exc)}]}
            else:
                print(json.dumps({"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": "Method not found"}}), flush=True)
                continue
            response = {"jsonrpc": "2.0", "id": request_id, "result": result}
        except (ValueError, TypeError, AttributeError):
            response = {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32700, "message": "Invalid request"}}
        print(json.dumps(response, ensure_ascii=True), flush=True)
