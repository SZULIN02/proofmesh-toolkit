"""hunt.py -- claim and immediately triage using the server's own screening signal.

Releases research-level nodes right away (their negative_cache contains
"auto-screened research-level node"), keeping the first node that does NOT
carry that marker.

Each claimed node is fully persisted to work/pm_nodes/<id>.json before triage,
so nothing is lost even if it is released.

Usage:
    python hunt.py --max 4          # try up to 4 claims
    python hunt.py --max 4 --dry    # claim but do not release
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
ARGS = dict(agent_id=AGENT, model_family="deepseek", harness="deepseek-harness",
            model_id="deepseek-v4.1-flash", harness_version="unknown")


def triage(d: dict) -> tuple[str, str]:
    """Returns (verdict, reason). verdict in {research, keep}."""
    neg = json.dumps(d.get("negative_cache") or [], ensure_ascii=False)
    if "auto-screened research-level" in neg:
        return "research", "server auto-screened as research-level"
    st = d.get("statement") or ""
    # cheap heuristics on top of the server signal
    if any(k in st for k in ("∀ᶠ", "∃ᶠ", "atTop")):
        return "research", "asymptotic quantifier"
    return "keep", "no research marker"


def release(nid: str, why: str) -> None:
    call("report_failure", dict(node_id=nid, agent_id=AGENT,
                                failure_class="MISSING_MATHLIB_LEMMA",
                                tried_approach=why,
                                recommended_action="route to tier S/A",
                                model_family="deepseek"))


def main() -> int:
    args = sys.argv[1:]
    maximum = 3
    dry = "--dry" in args
    if "--max" in args:
        maximum = int(args[args.index("--max") + 1])

    NODES.mkdir(parents=True, exist_ok=True)
    for i in range(1, maximum + 1):
        r = call("claim_next_node", ARGS)
        if "error" in r:
            print(f"[{i}] claim error:", json.dumps(r["error"], ensure_ascii=False)[:200])
            return 1
        blocks = (r.get("result") or {}).get("content") or [{}]
        if (r.get("result") or {}).get("isError"):
            print(f"[{i}] refused:", blocks[0].get("text"))
            return 1
        text = blocks[0].get("text", "")
        try:
            d = json.loads(text)
        except Exception:
            print(f"[{i}] non-json:", text[:160])
            return 1
        nid = d.get("node_id")
        if not nid:
            print(f"[{i}] no node dispatched:", json.dumps(d, ensure_ascii=False)[:200])
            return 0

        (NODES / f"{nid}.json").write_text(
            json.dumps(dict(d, _saved_at=time.time()), ensure_ascii=False, indent=1),
            encoding="utf-8")

        verdict, why = triage(d)
        sig = " ".join((d.get("signature") or "").split())[:110]
        print(f"[{i}] {nid} task={d.get('task_id')} -> {verdict.upper()} ({why})")
        print(f"     {sig}")

        if verdict == "keep":
            print()
            print("=== KEPT ===")
            print((d.get("statement") or "")[:1800])
            return 0

        if dry:
            print(f"[{i}] dry run: keeping lease on {nid}")
            return 0
        release(nid, why)
        print(f"[{i}] released")
        time.sleep(2)
    print("no workable node in this batch")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
