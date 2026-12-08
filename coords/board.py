"""board.py -- DSH side of the shared CLAIM-BOARD.

Usage:
    python board.py add <event> <node_id> "<detail>"
    python board.py show [n]
    python board.py latest <member>
"""
from __future__ import annotations
import sys as _sys
from pathlib import Path as _CfgPath
_sys.path.insert(0, str(_CfgPath(__file__).resolve().parent.parent))
import config as cfg  # noqa: E402

import sys
import time
from pathlib import Path

BOARD = cfg.BOARD
MEMBER = "dsh"


def add(event: str, node_id: str, detail: str = "", member: str = MEMBER) -> None:
    line = (f"{time.strftime('%Y-%m-%d %H:%M:%S')} | {member} | {event} | "
            f"{node_id} | {detail}\n")
    with BOARD.open("a", encoding="utf-8") as fh:
        fh.write(line)


def tail(n: int = 20) -> list[str]:
    if not BOARD.exists():
        return []
    return BOARD.read_text(encoding="utf-8").splitlines()[-n:]


def latest(member: str | None = None) -> str | None:
    for line in reversed(tail(200)):
        if " | " not in line:
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) < 5:
            continue
        if member and parts[1] != member:
            continue
        return line
    return None


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    cmd = sys.argv[1]
    if cmd == "add":
        if len(sys.argv) < 4:
            print("usage: board.py add <event> <node_id> [detail]")
            return 1
        add(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else "")
        print("appended")
    elif cmd == "show":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
        for line in tail(n):
            print(line)
    elif cmd == "latest":
        m = sys.argv[2] if len(sys.argv) > 2 else None
        line = latest(m)
        print(line or "(no entries)")
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
