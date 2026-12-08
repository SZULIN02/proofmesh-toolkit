"""find_workable.py -- find tasks whose dependencies are ALL in the trusted snapshot.

For each available task:
  1. fetch its full record via prepare
  2. resolve depends_on ids to Lean module names
  3. check every module against verified-imports.json
  4. rank by (actionable, points, statement length)

An "actionable" task has non-empty deps and every dep module already trusted,
i.e. it is a genuine skeleton-fill that can be written today.
"""
from __future__ import annotations
import sys as _sys
from pathlib import Path as _CfgPath
_sys.path.insert(0, str(_CfgPath(__file__).resolve().parent.parent))
import config as cfg  # noqa: E402

import json
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = cfg.WORK
WORK = ROOT / "work"
PY = sys.executable

# task id -> Lean module name is not 1:1, so we match by the PascalCase tail.
def pascal(tid: str) -> str:
    tail = tid.split("-", 2)[-1]
    return "".join(p.capitalize() for p in tail.replace("_", "-").split("-"))


def load_trusted() -> dict:
    cache = WORK / "verified-imports-cache.json"
    try:
        raw = cache.read_bytes()
        return json.loads(raw)
    except Exception:
        pass
    raw = urllib.request.urlopen(urllib.request.Request(
        "https://www.goldbach.tech/verified-imports.json",
        headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
    cache.write_bytes(raw)
    return json.loads(raw)


def main() -> int:
    trusted = load_trusted()
    mods = trusted if isinstance(trusted, dict) else {}
    print("trusted modules:", len(mods), flush=True)

    tasks_file = WORK / "t_all.json"
    d = json.loads(tasks_file.read_text(encoding="utf-8-sig"))
    ts = d.get("tasks") or []
    print("tasks:", len(ts), flush=True)

    # only look at short / low-point tasks first
    cand = [t for t in ts if (t.get("statement_chars") or 9999) <= 1500]
    cand.sort(key=lambda t: t.get("points", 0))

    actionable, blocked, nodeps = [], [], []
    for t in cand[:60]:
        tid = t["id"]
        try:
            out = subprocess.check_output(
                [PY, "tools/goldbach.py", "prepare", tid],
                cwd=ROOT, stderr=subprocess.DEVNULL, timeout=60).decode("utf-8", "replace")
            g = json.loads(out)["gap"]
        except Exception:
            continue
        deps = g.get("depends_on") or []
        if not deps:
            nodeps.append((t, g))
            continue
        missing = []
        for dep in deps:
            key = pascal(dep)
            hit = [k for k in mods if key in k]
            if not hit:
                missing.append(dep)
        if missing:
            blocked.append((t, g, missing))
        else:
            actionable.append((t, g, deps))

    print()
    print("=" * 70)
    print("ACTIONABLE (all deps trusted):", len(actionable))
    for t, g, deps in actionable:
        print(f"  {t['points']:>5} pts  ch={t.get('statement_chars',0):>4}  {t['id']}")
        print(f"        deps: {', '.join(deps)}")
        print(f"        deps_proved: {g.get('depends_proved')}")
    if not actionable:
        print("  (none)")

    print()
    print("BLOCKED (dep proved but not synced):", len(blocked))
    for t, g, missing in blocked[:8]:
        print(f"  {t['points']:>5} pts  {t['id']}")
        print(f"        missing: {', '.join(missing)}")

    print()
    print("NO DEPS (need a self-contained proof):", len(nodeps))
    for t, g in nodeps[:6]:
        print(f"  {t['points']:>5} pts  ch={t.get('statement_chars',0):>4}  {t['id']}")

    (WORK / "workable.json").write_text(json.dumps(
        {"actionable": [t["id"] for t, *_ in actionable],
         "blocked": [[t["id"], m] for t, _, m in blocked],
         "nodeps": [t["id"] for t, _ in nodeps]},
        ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
