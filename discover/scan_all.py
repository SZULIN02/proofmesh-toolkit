"""Aggregate all desks and filter for plausibly-workable tasks."""
import sys as _sys
from pathlib import Path as _CfgPath
_sys.path.insert(0, str(_CfgPath(__file__).resolve().parent.parent))
import config as cfg  # noqa: E402
import glob
import json
import os
import re

BASE = str(cfg.WORK)
NUM = ("Prime", "Zeta", "LFunction", "DirichletCharacter", "vonMangoldt",
       "Riemann", "riemann", "minFac", "Semiprime", "Liouville", "liouville")
rows = []
per_desk = {}
for path in sorted(glob.glob(os.path.join(BASE, "all_*.json"))):
    slug = os.path.basename(path)[4:-5]
    try:
        d = json.load(open(path, encoding="utf-8-sig"))
    except Exception as e:
        print(f"skip {slug}: {e}")
        continue
    ts = d.get("tasks") or []
    per_desk[slug] = (d.get("available"), len(ts))
    for t in ts:
        st = t.get("statement") or ""
        rows.append({
            "slug": slug,
            "id": t["id"],
            "pts": t["points"],
            "claims": t.get("active_claims", 0),
            "chars": len(st),
            "stmt": st,
        })

print("=== per desk (available / fetched) ===")
for k, (a, n) in per_desk.items():
    print("  %-22s %4s / %4d" % (k, a, n))
print("total rows:", len(rows))

# filter: short, non-arithmetic, few conjunctions
cands = []
for r in rows:
    st = r["stmt"]
    if not st:
        continue
    if any(k in st for k in NUM):
        continue
    if r["chars"] > 1200:
        continue
    if st.count("\u2227") > 1:          # more than one top-level ∧
        continue
    cands.append(r)

cands.sort(key=lambda r: (r["pts"], r["chars"]))
print()
print("=== candidates (non-arithmetic, <1200 chars, <=1 conjunction):", len(cands))
for r in cands[:25]:
    print("-" * 78)
    print("%-22s %5d pts c=%d ch=%4d" % (r["slug"], r["pts"], r["claims"], r["chars"]))
    print("  id:", r["id"])
    print("  ", " ".join(r["stmt"].split())[:260])
