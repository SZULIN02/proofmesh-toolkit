"""Minimal ProofMesh MCP JSON-RPC client (streamable HTTP).

Talks to the Host's /mcp endpoint directly with a pm_device_ bearer token,
so no Codex / Claude Code CLI is needed.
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

TOKEN_FILE = cfg.DEVICE_TOKEN_FILE
CANDIDATE_URLS = [
    os.environ.get("PM_MCP_URL", ""),
    "https://proofmesh.goldbach.tech/mcp",
    "https://8.130.165.51/mcp",
]


def token() -> str:
    return TOKEN_FILE.read_text(encoding="utf-8").strip()


def rpc(url: str, tok: str, method: str, params: dict | None = None,
        *, session: str | None = None, timeout: int = 30):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                       "params": params or {}}).encode()
    headers = {
        "Authorization": "Bearer " + tok,
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if session:
        headers["Mcp-Session-Id"] = session
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", "replace")
        sid = resp.headers.get("Mcp-Session-Id") or resp.headers.get("mcp-session-id")
        ctype = resp.headers.get("Content-Type", "")
    # streamable HTTP may answer as SSE: pull the first data: line
    if "text/event-stream" in ctype or raw.lstrip().startswith(("event:", "data:")):
        for line in raw.splitlines():
            if line.startswith("data:"):
                raw = line[5:].strip()
                break
    return json.loads(raw), sid


def main() -> int:
    tok = token()
    print(f"token: {tok[:18]}... len={len(tok)}")
    target = None
    for url in CANDIDATE_URLS:
        if not url:
            continue
        try:
            init, sid = rpc(url, tok, "initialize", {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "dsh-agent", "version": "1.0"},
            })
            print(f"[ok] {url}  session={sid}")
            target = (url, sid)
            break
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:200]
            print(f"[http {exc.code}] {url} :: {body}")
        except Exception as exc:  # noqa: BLE001
            print(f"[fail] {url} :: {type(exc).__name__} {exc}")
    if not target:
        return 1

    url, sid = target
    try:
        tools, _ = rpc(url, tok, "tools/list", {}, session=sid)
    except urllib.error.HTTPError as exc:
        print(f"[http {exc.code}] tools/list :: {exc.read().decode('utf-8','replace')[:300]}")
        return 1

    items = (tools.get("result") or {}).get("tools") or []
    print(f"\ntools: {len(items)}")
    for t in items:
        print(f"  - {t.get('name')}: {(t.get('description') or '')[:80]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
