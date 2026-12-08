"""ProofMesh MCP JSON-RPC CLI.

    python pm_call.py schema <tool>            # show a tool's input schema
    python pm_call.py call <tool> '<json>'     # invoke a tool
    python pm_call.py list                     # list tool names

Talks to https://proofmesh.goldbach.tech/mcp with the pm_device_ bearer token
in ~/.proofmesh/stardust_token.txt.
"""
from __future__ import annotations
import sys as _sys
from pathlib import Path as _CfgPath
_sys.path.insert(0, str(_CfgPath(__file__).resolve().parent.parent))
import config as cfg  # noqa: E402

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

AGENT_FILE = cfg.AGENT_TOKEN_FILE
AGENT_FILE = cfg.AGENT_TOKEN_FILE
TOKEN_FILE = AGENT_FILE if AGENT_FILE.exists() else cfg.DEVICE_TOKEN_FILE
URL = os.environ.get("PM_MCP_URL", "https://proofmesh.goldbach.tech/mcp")


def token() -> str:
    return TOKEN_FILE.read_text(encoding="utf-8").strip()


def rpc(method: str, params: dict | None = None, *, timeout: int = 60):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                       "params": params or {}}).encode()
    headers = {
        "Authorization": "Bearer " + token(),
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    req = urllib.request.Request(URL, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", "replace")
        ctype = resp.headers.get("Content-Type", "")
    if "text/event-stream" in ctype or raw.lstrip().startswith(("event:", "data:")):
        for line in raw.splitlines():
            if line.startswith("data:"):
                raw = line[5:].strip()
                break
    return json.loads(raw)


def call(tool: str, arguments: dict) -> dict:
    return rpc("tools/call", {"name": tool, "arguments": arguments})


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    cmd = sys.argv[1]
    if cmd == "list":
        res = rpc("tools/list", {})
        for t in (res.get("result") or {}).get("tools") or []:
            print(t.get("name"))
        return 0
    if cmd == "schema":
        res = rpc("tools/list", {})
        want = sys.argv[2]
        for t in (res.get("result") or {}).get("tools") or []:
            if t.get("name") == want:
                print(json.dumps(t, ensure_ascii=False, indent=2))
                return 0
        print(f"no such tool: {want}")
        return 1
    if cmd == "call":
        tool = sys.argv[2]
        args = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
        res = call(tool, args)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    print(f"unknown command: {cmd}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
