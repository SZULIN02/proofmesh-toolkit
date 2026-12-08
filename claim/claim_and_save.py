"""claim_and_save.py -- claim one node and persist EVERYTHING immediately.

Why: the claim response contains statement / template / guidance / bulletin /
notes_count, and it is the ONLY chance to read them cheaply. Previously the
lease was lost before the statement was captured.

Usage:
    python claim_and_save.py                 # claim_next_node
    python claim_and_save.py --node <id>     # claim a specific node
    python claim_and_save.py --dump <id>     # just print a saved record
"""
from __future__ import annotations
import sys as _sys
from pathlib import Path as _CfgPath
_sys.path.insert(0, str(_CfgPath(__file__).resolve().parent.parent))
import config as cfg  # noqa: E402

import json
import sys
import time
from pathlib import Path

from pm_call import call  # noqa: E402

WORK = cfg.WORK
NODES = WORK / "pm_nodes"
AGENT = cfg.AGENT_ID
if not AGENT:
    raise SystemExit("set PROOFMESH_AGENT_ID to your own agent id (stardust:prover-N-xxxxxxxx)")


def save(d: dict) -> Path:
    NODES.mkdir(parents=True, exist_ok=True)
    nid = d.get("node_id") or "unknown"
    p = NODES / f"{nid}.json"
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return p


def summarize(d: dict) -> None:
    print("node       :", d.get("node_id"))
    print("task       :", d.get("task_id"))
    print("epoch      :", d.get("lease_epoch"))
    print("expires    :", d.get("lease_expires_at"))
    print("imports    :", d.get("imports"))
    print("tags       :", d.get("task_tags"))
    print("bulletin   :", len(d.get("task_bulletin") or []), "entries")
    print("peer notes :", d.get("untrusted_notes_count"))
    print("neg cache  :", len(d.get("negative_cache") or []))
    print()
    print("=== STATEMENT ===")
    print((d.get("statement") or "")[:2200])
    print()
    print("=== TEMPLATE (head) ===")
    print((d.get("template") or "")[:900])
    print()
    if d.get("planner_guidance"):
        print("=== PLANNER GUIDANCE ===")
        print(d["planner_guidance"][:1200])


def main() -> int:
    args = sys.argv[1:]
    if args and args[0] == "--dump":
        p = NODES / f"{args[1]}.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        summarize(d)
        return 0

    if args and args[0] == "--node":
        r = call("claim_node", dict(
            node_id=args[1], agent_id=AGENT, model_family="deepseek",
            harness="deepseek-harness", model_id="deepseek-v4.1-flash",
            harness_version="unknown"))
    else:
        r = call("claim_next_node", dict(
            agent_id=AGENT, model_family="deepseek", harness="deepseek-harness",
            model_id="deepseek-v4.1-flash", harness_version="unknown"))

    if "error" in r:
        print("ERROR:", json.dumps(r["error"], ensure_ascii=False)[:400])
        return 1

    blocks = (r.get("result") or {}).get("content") or [{}]
    if (r.get("result") or {}).get("isError"):
        print("REFUSED:", blocks[0].get("text"))
        return 1

    text = blocks[0].get("text", "")
    try:
        d = json.loads(text)
    except Exception:
        print("NON-JSON:", text[:300])
        return 1

    if not isinstance(d, dict) or not d.get("node_id"):
        print("NO NODE:", json.dumps(d, ensure_ascii=False)[:300])
        return 1

    recorded = dict(d, _saved_at=time.time())
    p = save(recorded)
    # 写共用看板
    try:
        from board import add as board_add
        board_add("CLAIMED", d.get("node_id") or "-",
                  f"task={d.get('task_id')} diff={d.get('node_difficulty')} "
                  f"dist={d.get('tier_distance')} epoch={d.get('lease_epoch')}")
    except Exception as exc:
        print("board append failed:", exc)
    print("saved ->", p.name)
    print()
    summarize(d)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
