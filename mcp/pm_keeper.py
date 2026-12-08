"""Keep a ProofMesh Prover agent session alive AND renew the node lease.

Two channels are needed:
  * REST  /api/me/agents/heartbeat        keeps the agent session alive
  * MCP   renew_lease {node_id, agent_id} keeps the *node* lease alive

The node id comes from work/current_node.txt (written by whatever claimed it).
Stop by writing work/PM_STOP.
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
from pathlib import Path

ROOT = cfg.WORK
SRC = ROOT / "work" / "pm_src"
sys.path.insert(0, str(SRC))

def rest_request(token: str, path: str, body: dict) -> dict:
    """Minimal bearer-token JSON POST.

    Replaces the platform client's Connection class so this toolkit stays
    pure-stdlib.
    """
    data = json.dumps(body).encode()
    req = urllib.request.Request(
        HOST + path, data=data,
        headers={"Authorization": "Bearer " + token,
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))

HOST = cfg.HOST
DEV_FILE = cfg.DEVICE_TOKEN_FILE
AGT_FILE = cfg.AGENT_TOKEN_FILE
SESS = ROOT / "work" / "agent_session.json"
NODE = ROOT / "work" / "current_node.txt"
LOG = ROOT / "work" / "pm_keeper.log"
STOP = ROOT / "work" / "PM_STOP"
MCP = cfg.MCP_URL
INTERVAL = 30
MAX_HOURS = 24


def log(msg: str) -> None:
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(time.strftime("%Y-%m-%d %H:%M:%S  ") + msg + "\n")


def mcp_call(token: str, tool: str, args: dict) -> dict:
    import urllib.error
    import urllib.request

    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": tool, "arguments": args}}).encode()
    req = urllib.request.Request(MCP, data=body, headers={
        "Authorization": "Bearer " + token,
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8", "replace")
        ctype = resp.headers.get("Content-Type", "")
    if "text/event-stream" in ctype or raw.lstrip().startswith(("event:", "data:")):
        for line in raw.splitlines():
            if line.startswith("data:"):
                raw = line[5:].strip()
                break
    return json.loads(raw)


def main() -> int:
    dev = DEV_FILE.read_text(encoding="utf-8").strip()
    started = time.monotonic()
    agent_tok = agent_id = None
    log("keeper start")
    while not STOP.exists() and (time.monotonic() - started) < MAX_HOURS * 3600:
        if not agent_tok and SESS.exists():
            try:
                old = json.loads(SESS.read_text(encoding="utf-8"))
                agent_tok, agent_id = old.get("token"), old.get("agent_id")
            except Exception:
                pass
        if not agent_tok:
            try:
                r = rest_request(dev, "/api/me/agents/attach", {"slot": 1})
                agent_tok, agent_id = r["token"], r["agent_id"]
                SESS.write_text(json.dumps(r), encoding="utf-8")
                AGT_FILE.write_text(agent_tok, encoding="utf-8")
                log(f"attach ok agent={agent_id}")
            except Exception as exc:  # noqa: BLE001
                body = b""
                try:
                    body = exc.read()  # type: ignore[attr-defined]
                except Exception:
                    pass
                log(f"attach fail {str(exc)[:60]} {body[:100].decode('utf-8','replace')}")
                time.sleep(INTERVAL)
                continue

        # 1) session heartbeat (REST)
        try:
            state = rest_request(agent_tok, "/api/me/agents/heartbeat", {})
            log(f"heartbeat ok node={state.get('node_id')} stop={state.get('stop')}")
            if state.get("stop"):
                log("server asked stop")
                break
        except Exception as exc:  # noqa: BLE001
            code = getattr(exc, "code", None)
            body = b""
            try:
                body = exc.read()  # type: ignore[attr-defined]
            except Exception:
                pass
            log(f"heartbeat fail {code or type(exc).__name__} {body[:110].decode('utf-8','replace')}")
            agent_tok = None
            try:
                SESS.unlink(missing_ok=True)
                AGT_FILE.unlink(missing_ok=True)
            except Exception:
                pass
            time.sleep(2)
            continue

        # 2) node lease renewal (MCP), only if we hold a node
        if NODE.exists():
            try:
                nid = NODE.read_text(encoding="utf-8").strip()
            except Exception:
                nid = ""
            if nid:
                try:
                    res = mcp_call(agent_tok, "renew_lease",
                                   {"node_id": nid, "agent_id": agent_id})
                    ro = (res.get('result') or {})
                    blk = ro.get('content') or [{}]
                    is_err = (bool(ro.get('isError')) or bool(blk[0].get('isError'))
                              or ('error' in res))
                    if is_err:
                        msg = blk[0].get('text') or json.dumps(res.get('error'), ensure_ascii=False)
                        log(f"renew FAIL {str(msg)[:140]}")
                    else:
                        log(f"renew ok {nid}")
                except Exception as exc:  # noqa: BLE001
                    log(f"renew exc {type(exc).__name__} {str(exc)[:100]}")
        time.sleep(INTERVAL)
    log("keeper end")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
