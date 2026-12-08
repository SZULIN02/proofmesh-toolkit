"""grab.py -- attach and claim in ONE shot, to beat the short token lifetime.

Usage:
    python grab.py <node_id> [<node_id> ...]
"""
from __future__ import annotations
import sys as _sys
from pathlib import Path as _CfgPath
_sys.path.insert(0, str(_CfgPath(__file__).resolve().parent.parent))
import config as cfg  # noqa: E402

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

def attach(slot: int = 3) -> dict:
    """Attach to a Prover slot and return the session dict.

    Uses the long-lived device token; the returned `token` is short-lived
    (minutes), so claim immediately after calling this.
    """
    dev = cfg.device_token()
    body = json.dumps({"slot": slot}).encode()
    req = urllib.request.Request(
        cfg.HOST + "/api/me/agents/attach",
        data=body,
        headers={"Authorization": "Bearer " + dev,
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))

HOST = cfg.HOST
MCP = cfg.MCP_URL
WORK = cfg.WORK
DEV = cfg.DEVICE_TOKEN_FILE
BOARD = cfg.BOARD
STATUS = cfg.SHARED / 'dsh-status.md'


def mcp(tok: str, tool: str, args: dict) -> dict:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": tool, "arguments": args}}).encode()
    req = urllib.request.Request(MCP, data=body, headers={
        "Authorization": "Bearer " + tok,
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream"})
    with urllib.request.urlopen(req, timeout=45) as resp:
        raw = resp.read().decode("utf-8", "replace")
        ctype = resp.headers.get("Content-Type", "")
    if "text/event-stream" in ctype or raw.lstrip().startswith(("event:", "data:")):
        for line in raw.splitlines():
            if line.startswith("data:"):
                raw = line[5:].strip()
                break
    return json.loads(raw)


def board(event: str, node: str, detail: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} | dsh | {event} | {node} | {detail}\n"
    with BOARD.open("a", encoding="utf-8") as fh:
        fh.write(line)


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: grab.py <node_id> ...")
        return 1
    targets = sys.argv[1:]
    dev = DEV.read_text(encoding="utf-8").strip()

    # attach as late as possible
    agent = attach(slot=3)
    tok, aid = agent["token"], agent["agent_id"]
    (cfg.AGENT_TOKEN_FILE).write_text(tok, encoding="utf-8")
    (WORK / "agent_session.json").write_text(json.dumps(agent), encoding="utf-8")
    print(f"attach ok: {aid}")
    board("SEEN", "-", "attach slot2 ok，准备 claim")

    for nid in targets:
        try:
            r = mcp(tok, "claim_node", {
                "node_id": nid, "agent_id": aid, "model_family": "deepseek",
                "harness": "deepseek-harness", "model_id": "deepseek-v4.1-flash",
                "harness_version": "unknown"})
        except urllib.error.HTTPError as exc:
            print(f"{nid} HTTP {exc.code}: {exc.read()[:150]}")
            continue
        ro = r.get("result") or {}
        blk = (ro.get("content") or [{}])[0]
        if ro.get("isError") or blk.get("isError"):
            print(f"{nid} REFUSED: {blk.get('text')}")
            board("BLOCKED", nid, f"claim refused: {str(blk.get('text'))[:80]}")
            continue
        try:
            d = json.loads(blk.get("text", "{}"))
        except Exception:
            print(f"{nid} bad json: {blk.get('text', '')[:150]}")
            continue
        print()
        print("=" * 68)
        print("CLAIMED:", nid)
        print("task:", d.get("task_id"), "| epoch:", d.get("lease_epoch"))
        print("expires:", d.get("lease_expires_at"))
        print("imports:", d.get("imports"))
        print()
        print("=== STATEMENT ===")
        print((d.get("statement") or "")[:1000])
        (WORK / "pm_nodes").mkdir(parents=True, exist_ok=True)
        (WORK / f"pm_nodes/{nid}.json").write_text(
            json.dumps(dict(d, _saved_at=time.time()), ensure_ascii=False, indent=1),
            encoding="utf-8")
        (WORK / "current_node.txt").write_text(nid, encoding="utf-8")
        board("CLAIMED", nid,
              f"task={d.get('task_id')} diff={d.get('node_difficulty')} epoch={d.get('lease_expires_at')}")
        return 0
    print("nothing claimed")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
