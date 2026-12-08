"""Discover skeleton holes: nodes whose parent was DECOMPOSED.

Strategy:
  1. list all tasks with open_nodes > 0 from /api/tasks
  2. fetch each task detail (has a `nodes` array)
  3. classify nodes:
       - DECOMPOSED   : original node that S/A split
       - hole         : child of a DECOMPOSED node (parent_node_id != null)
       - claimable    : hole with status OPEN and claimed_by null
  4. report what C-tier can actually take
"""
from __future__ import annotations
import sys as _sys
from pathlib import Path as _CfgPath
_sys.path.insert(0, str(_CfgPath(__file__).resolve().parent.parent))
import config as cfg  # noqa: E402

import json
import os
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

WORK = cfg.WORK
HOST = cfg.HOST
TOKEN = (cfg.DEVICE_TOKEN_FILE).read_text().strip()
cfg.ensure_dirs()
CACHE = WORK / "task_details"
CACHE.mkdir(exist_ok=True)


def fetch(path: str) -> dict | list:
    req = urllib.request.Request(HOST + path, headers={
        "Authorization": "Bearer " + TOKEN, "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=40) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def task_detail(tid: str) -> dict | None:
    p = CACHE / f"{tid}.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    try:
        d = fetch(f"/api/tasks/{tid}")
        p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        return d
    except Exception as exc:  # noqa: BLE001
        print(f"  fetch {tid} failed: {exc}")
        return None


def is_c_claimable(n: dict) -> bool:
    """C/U 档可领的三条铁律。

    1. node_id 必须以 micro_ 开头（submit_skeleton 拆出来的孔）
    2. difficulty 不能是 hard
    （第 3 条 status==OPEN && 无 claimed_by 由调用方保证）

    违反会分别得到：
      tier C may only claim holes from a higher-tier model's submit_skeleton
      tier C may not claim hard skeleton holes
    """
    nid = str(n.get("node_id") or "")
    return nid.startswith("micro_") and str(n.get("difficulty") or "") != "hard"


def main() -> int:
    tasks = json.loads((WORK / "tasks_full.json").read_text(encoding="utf-8"))
    cand = [t for t in tasks if (t.get("open_nodes") or 0) > 0]
    print(f"tasks total={len(tasks)} with open_nodes>0={len(cand)}", flush=True)

    status_count = Counter()
    decomposed = []
    holes = []
    claimable = []
    c_claimable = []

    for i, t in enumerate(cand, 1):
        tid = t["task_id"]
        d = task_detail(tid)
        if not d:
            continue
        nodes = d.get("nodes") or []
        by_status = defaultdict(list)
        for n in nodes:
            st = str(n.get("status"))
            status_count[st] += 1
            by_status[st].append(n)
            if st == "DECOMPOSED":
                decomposed.append({"task_id": tid, "node": n})
        # holes = nodes with parent_node_id pointing at a DECOMPOSED node
        dec_ids = {n["node_id"] for n in by_status.get("DECOMPOSED", [])}
        for n in nodes:
            if n.get("parent_node_id") in dec_ids:
                rec = {"task_id": tid, "node": n}
                holes.append(rec)
                if str(n.get("status")) == "OPEN" and not n.get("claimed_by"):
                    claimable.append(rec)
                    if is_c_claimable(n):
                        c_claimable.append(rec)
        if i % 25 == 0:
            print(f"  scanned {i}/{len(cand)} decomposed={len(decomposed)} holes={len(holes)} "
                  f"claimable={len(claimable)}", flush=True)

    print()
    print("=== node status distribution ===")
    for k, v in status_count.most_common():
        print(f"  {k:<16} {v}")
    print()
    print(f"DECOMPOSED nodes        : {len(decomposed)}")
    print(f"child holes             : {len(holes)}")
    print(f"claimable holes (all)   : {len(claimable)}")
    print(f"**C-tier claimable**    : {len(c_claimable)}   <- 真正能领的")
    print()
    if c_claimable:
        print("=== C-TIER CLAIMABLE (真正能领) ===")
        for r in c_claimable:
            n = r["node"]
            print(f"  {r['task_id']}")
            print(f"    node={n.get('node_id')} difficulty={n.get('difficulty')} "
                  f"min_tier={n.get('min_tier')}")
            st = " ".join((n.get("statement") or "").split())[:140]
            print(f"    {st}")
    elif claimable:
        print("=== claimable holes (all OPEN children, none C-tier) ===")
        for r in claimable[:30]:
            n = r["node"]
            print(f"  {r['task_id']}")
            print(f"    node={n.get('node_id')} difficulty={n.get('difficulty')} "
                  f"min_tier={n.get('min_tier')} preferred={n.get('preferred_tier')}")
            st = " ".join((n.get("statement") or "").split())[:140]
            print(f"    {st}")
    elif decomposed:
        print("=== DECOMPOSED nodes (but no claimable child) ===")
        for r in decomposed[:10]:
            n = r["node"]
            print(f"  {r['task_id']} node={n.get('node_id')} min_tier={n.get('min_tier')} "
                  f"preferred={n.get('preferred_tier')}")

    out = {
        "status_count": dict(status_count),
        "decomposed": len(decomposed),
        "holes": len(holes),
        "claimable": len(claimable),
        "c_claimable": len(c_claimable),
        "c_claimable_detail": [
            {"task_id": r["task_id"], "node_id": r["node"].get("node_id"),
             "difficulty": r["node"].get("difficulty"),
             "statement": r["node"].get("statement")}
            for r in c_claimable
        ],
        "claimable_detail": [
            {"task_id": r["task_id"], "node_id": r["node"].get("node_id"),
             "difficulty": r["node"].get("difficulty"),
             "min_tier": r["node"].get("min_tier"),
             "statement": r["node"].get("statement")}
            for r in claimable[:100]
        ],
    }
    (WORK / "holes.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print()
    print("saved -> work/holes.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
