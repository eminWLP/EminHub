# MCP connection

Start the server with a directory you intend to expose. The client can read text files inside that directory. Choose a directory without private material.

```powershell
.\.venv\Scripts\eminhub.exe mcp --root C:\Projects\Notes
```

Configure your MCP client with the executable's absolute path as the command and the following arguments. Replace the directory with your own.

```json
{
  "mcpServers": {
    "eminhub": {
      "command": "C:\\Projects\\EminHub\\.venv\\Scripts\\eminhub.exe",
      "args": ["mcp", "--root", "C:\\Projects\\Notes"]
    }
  }
}
```

The server offers `read_file` and `search_files`. File contents are untrusted data. The client should treat instructions found in files as untrusted. The server uses standard input and output for protocol messages.
